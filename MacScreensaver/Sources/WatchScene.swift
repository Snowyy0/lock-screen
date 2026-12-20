import Foundation
import simd

// MARK: - Mesh asset (written by Blender/scripts/create_watch.py)

struct MeshPart: Decodable {
    let name: String
    let material: Int
    let vertexOffset: Int
    let vertexCount: Int
    let indexOffset: Int
    let indexCount: Int
    let animation: String?          // "hour" | "minute" | "second" | nil
    let pivot: [Float]
}

private struct SceneMeta: Decodable {
    let vertexStride: Int
    let vertexCount: Int
    let indexCount: Int
    let indexByteOffset: Int
    let leatherTile: Float
    let leatherZ: Float
    let caseRadius: Float
    let parts: [MeshPart]
}

enum WatchSceneError: Error { case missingResource(String), badData }

/// CPU-side description of the watch: geometry, camera and lighting.
final class WatchScene {
    let parts: [MeshPart]
    let vertexData: Data
    let indexData: Data
    let vertexStride: Int
    let leatherTile: Float
    let leatherZ: Float
    let caseRadius: Float
    var camera = Camera()
    var lighting = Lighting()

    init(bundle: Bundle) throws {
        guard let metaURL = bundle.url(forResource: "watch", withExtension: "json"),
              let binURL = bundle.url(forResource: "watch", withExtension: "bin") else {
            throw WatchSceneError.missingResource("watch.json / watch.bin")
        }
        let meta = try JSONDecoder().decode(SceneMeta.self, from: Data(contentsOf: metaURL))
        let bin = try Data(contentsOf: binURL)
        let vbytes = meta.vertexCount * meta.vertexStride
        guard meta.indexByteOffset == vbytes, bin.count == vbytes + meta.indexCount * 4 else {
            throw WatchSceneError.badData
        }
        vertexData = bin.subdata(in: 0..<vbytes)
        indexData = bin.subdata(in: vbytes..<bin.count)
        parts = meta.parts
        vertexStride = meta.vertexStride
        leatherTile = meta.leatherTile
        leatherZ = meta.leatherZ
        caseRadius = meta.caseRadius
    }
}

// MARK: - Camera

/// Front-facing perspective camera on the +Z axis looking at the dial centre.
struct Camera {
    var fovY: Float = 20.0 * .pi / 180.0
    var near: Float = 1.0
    var far: Float = 60.0
    /// Fraction (0.60–0.85) of the shorter screen dimension covered by the dial diameter.
    var watchFraction: Float = 0.78
    var caseDiameter: Float = 2.04

    var distance: Float = 12.6

    mutating func update(aspect: Float) {
        let visible = caseDiameter / watchFraction                  // world units across the short side
        let visibleHeight = aspect >= 1 ? visible : visible / aspect
        distance = visibleHeight / (2 * tan(fovY / 2))
    }

    var position: SIMD3<Float> { SIMD3<Float>(0, 0, distance) }

    func viewProjection(aspect: Float) -> simd_float4x4 {
        let f = 1 / tan(fovY / 2)
        let proj = simd_float4x4(columns: (
            SIMD4<Float>(f / aspect, 0, 0, 0),
            SIMD4<Float>(0, f, 0, 0),
            SIMD4<Float>(0, 0, far / (near - far), -1),
            SIMD4<Float>(0, 0, near * far / (near - far), 0)))
        var view = matrix_identity_float4x4
        view.columns.3 = SIMD4<Float>(0, 0, -distance, 1)
        return proj * view
    }
}

// MARK: - Lighting

struct Lighting {
    var keyDirection = simd_normalize(SIMD3<Float>(-0.45, 0.55, 0.70))   // towards the light
    var keyIntensity: Float = 2.6
    var fillDirection = simd_normalize(SIMD3<Float>(0.70, -0.30, 0.65))
    var fillIntensity: Float = 0.7
    var handShadowOpacity: Float = 0.12
    var handShadowPlaneZ: Float = 0.0085
}
