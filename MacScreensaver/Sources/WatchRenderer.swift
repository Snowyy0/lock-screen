import Foundation
import Metal
import MetalKit
import simd

/// Draws the watch. One instance per screen / preview view.
final class WatchRenderer: NSObject, MTKViewDelegate {
    private let gpu: MetalRenderer
    private let scene: WatchScene
    private let clock = ClockController()
    private var vertexBuffer: MTLBuffer
    private var indexBuffer: MTLBuffer
    private var aspect: Float = 16.0 / 9.0
    private(set) var preferences = WatchPreferences.load()

    init(view: MTKView, bundle: Bundle) throws {
        guard let device = view.device else { throw NSError(domain: "LuxuryWatch", code: 2) }
        gpu = try MetalRenderer(device: device, view: view, bundle: bundle)
        scene = try WatchScene(bundle: bundle)
        guard let vb = scene.vertexData.withUnsafeBytes({ device.makeBuffer(bytes: $0.baseAddress!, length: $0.count, options: .storageModeShared) }),
              let ib = scene.indexData.withUnsafeBytes({ device.makeBuffer(bytes: $0.baseAddress!, length: $0.count, options: .storageModeShared) })
        else { throw NSError(domain: "LuxuryWatch", code: 3) }
        vertexBuffer = vb
        indexBuffer = ib
        super.init()
        apply(preferences)
        updateAspect(view.drawableSize)
    }

    func apply(_ prefs: WatchPreferences) {
        preferences = prefs
        clock.tickingSecondHand = prefs.tickingSecondHand
        scene.camera.watchFraction = Float(prefs.watchHeightFraction)
        scene.camera.update(aspect: aspect)
    }

    func releaseResources() { gpu.releaseTextures() }

    // MARK: MTKViewDelegate
    func mtkView(_ view: MTKView, drawableSizeWillChange size: CGSize) { updateAspect(size) }

    private func updateAspect(_ size: CGSize) {
        guard size.width > 0, size.height > 0 else { return }
        aspect = Float(size.width / size.height)
        scene.camera.update(aspect: aspect)
    }

    func draw(in view: MTKView) {
        guard let rpd = view.currentRenderPassDescriptor,
              let drawable = view.currentDrawable,
              let cb = gpu.queue.makeCommandBuffer(),
              let enc = cb.makeRenderCommandEncoder(descriptor: rpd) else { return }

        let angles = clock.angles()                          // real system time, every frame
        let cam = scene.camera
        let L = scene.lighting
        let shadowDir = -L.keyDirection
        var frame = FrameUniforms(
            viewProj: cam.viewProjection(aspect: aspect),
            cameraPos: SIMD4<Float>(cam.position, 1),
            keyDir: SIMD4<Float>(L.keyDirection, L.keyIntensity),
            fillDir: SIMD4<Float>(L.fillDirection, L.fillIntensity),
            shadowDir: SIMD4<Float>(shadowDir, L.handShadowPlaneZ),
            params: SIMD4<Float>(Float(preferences.backgroundBrightness), 0, L.handShadowOpacity, 0),
            misc: SIMD4<Float>(scene.leatherTile, scene.leatherZ, scene.caseRadius, 0))

        enc.setCullMode(.none)                                // shader flips back-facing normals
        enc.setRenderPipelineState(gpu.mainPipeline)
        enc.setDepthStencilState(gpu.mainDepth)
        enc.setVertexBuffer(vertexBuffer, offset: 0, index: 0)
        enc.setVertexBytes(&frame, length: MemoryLayout<FrameUniforms>.stride, index: 1)
        enc.setFragmentBytes(&frame, length: MemoryLayout<FrameUniforms>.stride, index: 1)
        enc.setFragmentTexture(gpu.leatherAlbedo, index: 0)
        enc.setFragmentTexture(gpu.leatherNormal, index: 1)
        enc.setFragmentTexture(gpu.leatherRoughness, index: 2)
        enc.setFragmentSamplerState(gpu.sampler, index: 0)

        for part in scene.parts { draw(part, angles: angles, enc: enc) }

        // soft planar shadows of the three hands on the dial
        enc.setRenderPipelineState(gpu.shadowPipeline)
        enc.setDepthStencilState(gpu.shadowDepth)
        enc.setStencilReferenceValue(0)
        for part in scene.parts where part.animation != nil { draw(part, angles: angles, enc: enc) }

        enc.endEncoding()
        cb.present(drawable)
        cb.commit()
    }

    private func draw(_ part: MeshPart, angles: HandAngles, enc: MTLRenderCommandEncoder) {
        var model = matrix_identity_float4x4
        switch part.animation {
        case "hour":   model = WatchRenderer.rotationZ(-Float(angles.hour) * .pi / 180)
        case "minute": model = WatchRenderer.rotationZ(-Float(angles.minute) * .pi / 180)
        case "second": model = WatchRenderer.rotationZ(-Float(angles.second) * .pi / 180)
        default: break
        }
        var obj = ObjectUniforms(model: model, material: SIMD4<Float>(Float(part.material), 0, 0, 0))
        enc.setVertexBytes(&obj, length: MemoryLayout<ObjectUniforms>.stride, index: 2)
        enc.setFragmentBytes(&obj, length: MemoryLayout<ObjectUniforms>.stride, index: 2)
        enc.setVertexBuffer(vertexBuffer, offset: part.vertexOffset * scene.vertexStride, index: 0)
        enc.drawIndexedPrimitives(type: .triangle, indexCount: part.indexCount, indexType: .uint32,
                                  indexBuffer: indexBuffer, indexBufferOffset: part.indexOffset * 4)
    }

    /// Rotation about +Z through the origin (the dial centre, where all hand pivots sit).
    static func rotationZ(_ a: Float) -> simd_float4x4 {
        let c = cos(a), s = sin(a)
        return simd_float4x4(columns: (SIMD4<Float>(c, s, 0, 0), SIMD4<Float>(-s, c, 0, 0),
                                       SIMD4<Float>(0, 0, 1, 0), SIMD4<Float>(0, 0, 0, 1)))
    }
}
