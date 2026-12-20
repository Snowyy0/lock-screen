import Foundation
import Metal
import MetalKit
import simd

/// Must match FrameUniforms / ObjectUniforms in Shaders/Lighting.h.
struct FrameUniforms {
    var viewProj: simd_float4x4
    var cameraPos: SIMD4<Float>
    var keyDir: SIMD4<Float>
    var fillDir: SIMD4<Float>
    var shadowDir: SIMD4<Float>
    var params: SIMD4<Float>
    var misc: SIMD4<Float>
}

struct ObjectUniforms {
    var model: simd_float4x4
    var material: SIMD4<Float>
}

/// Owns the Metal device, queue, pipelines, depth/stencil states, sampler and textures.
final class MetalRenderer {
    let device: MTLDevice
    let queue: MTLCommandQueue
    let mainPipeline: MTLRenderPipelineState
    let shadowPipeline: MTLRenderPipelineState
    let mainDepth: MTLDepthStencilState
    let shadowDepth: MTLDepthStencilState
    let sampler: MTLSamplerState
    var leatherAlbedo: MTLTexture?
    var leatherNormal: MTLTexture?
    var leatherRoughness: MTLTexture?

    init(device: MTLDevice, view: MTKView, bundle: Bundle) throws {
        self.device = device
        guard let q = device.makeCommandQueue() else { throw NSError(domain: "LuxuryWatch", code: 1) }
        queue = q
        let library = try device.makeDefaultLibrary(bundle: bundle)

        // vertex layout: float3 position, float3 normal, float2 uv (32 bytes)
        let vd = MTLVertexDescriptor()
        vd.attributes[0].format = .float3; vd.attributes[0].offset = 0;  vd.attributes[0].bufferIndex = 0
        vd.attributes[1].format = .float3; vd.attributes[1].offset = 12; vd.attributes[1].bufferIndex = 0
        vd.attributes[2].format = .float2; vd.attributes[2].offset = 24; vd.attributes[2].bufferIndex = 0
        vd.layouts[0].stride = 32

        let main = MTLRenderPipelineDescriptor()
        main.label = "Watch"
        main.vertexFunction = library.makeFunction(name: "watch_vertex")
        main.fragmentFunction = library.makeFunction(name: "watch_fragment")
        main.vertexDescriptor = vd
        main.rasterSampleCount = view.sampleCount
        main.colorAttachments[0].pixelFormat = view.colorPixelFormat
        main.depthAttachmentPixelFormat = view.depthStencilPixelFormat
        main.stencilAttachmentPixelFormat = view.depthStencilPixelFormat
        mainPipeline = try device.makeRenderPipelineState(descriptor: main)

        let shadow = MTLRenderPipelineDescriptor()
        shadow.label = "HandShadow"
        shadow.vertexFunction = library.makeFunction(name: "shadow_vertex")
        shadow.fragmentFunction = library.makeFunction(name: "shadow_fragment")
        shadow.vertexDescriptor = vd
        shadow.rasterSampleCount = view.sampleCount
        let ca = shadow.colorAttachments[0]!
        ca.pixelFormat = view.colorPixelFormat
        ca.isBlendingEnabled = true
        ca.sourceRGBBlendFactor = .sourceAlpha
        ca.destinationRGBBlendFactor = .oneMinusSourceAlpha
        ca.sourceAlphaBlendFactor = .zero
        ca.destinationAlphaBlendFactor = .one
        shadow.depthAttachmentPixelFormat = view.depthStencilPixelFormat
        shadow.stencilAttachmentPixelFormat = view.depthStencilPixelFormat
        shadowPipeline = try device.makeRenderPipelineState(descriptor: shadow)

        let d1 = MTLDepthStencilDescriptor()
        d1.depthCompareFunction = .less
        d1.isDepthWriteEnabled = true
        mainDepth = device.makeDepthStencilState(descriptor: d1)!

        // Shadow: depth-test against the hands, write no depth, and use the stencil buffer so
        // overlapping projected triangles darken each pixel only once.
        let d2 = MTLDepthStencilDescriptor()
        d2.depthCompareFunction = .lessEqual
        d2.isDepthWriteEnabled = false
        let st = MTLStencilDescriptor()
        st.stencilCompareFunction = .equal
        st.stencilFailureOperation = .keep
        st.depthFailureOperation = .keep
        st.depthStencilPassOperation = .incrementClamp
        st.readMask = 0xFF
        st.writeMask = 0xFF
        d2.frontFaceStencil = st
        d2.backFaceStencil = st
        shadowDepth = device.makeDepthStencilState(descriptor: d2)!

        let sd = MTLSamplerDescriptor()
        sd.minFilter = .linear; sd.magFilter = .linear; sd.mipFilter = .linear
        sd.sAddressMode = .repeat; sd.tAddressMode = .repeat
        sd.maxAnisotropy = 8
        sampler = device.makeSamplerState(descriptor: sd)!

        let loader = MTKTextureLoader(device: device)
        leatherAlbedo = MetalRenderer.texture(loader, bundle, "leather_albedo", srgb: true)
        leatherNormal = MetalRenderer.texture(loader, bundle, "leather_normal", srgb: false)
        leatherRoughness = MetalRenderer.texture(loader, bundle, "leather_roughness", srgb: false)
    }

    private static func texture(_ loader: MTKTextureLoader, _ bundle: Bundle, _ name: String, srgb: Bool) -> MTLTexture? {
        guard let url = bundle.url(forResource: name, withExtension: "png") else { return nil }
        let options: [MTKTextureLoader.Option: Any] = [
            .SRGB: srgb,
            .generateMipmaps: true,
            .origin: MTKTextureLoader.Origin.bottomLeft,     // v increases with +Y, matches the generator
            .textureUsage: MTLTextureUsage.shaderRead.rawValue
        ]
        return try? loader.newTexture(URL: url, options: options)
    }

    /// Drop GPU resources (called when the screensaver stops).
    func releaseTextures() {
        leatherAlbedo = nil; leatherNormal = nil; leatherRoughness = nil
    }
}
