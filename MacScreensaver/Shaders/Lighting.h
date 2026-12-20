// Shared types + lighting prototypes for the watch shaders.
#ifndef LIGHTING_H
#define LIGHTING_H
#include <metal_stdlib>
using namespace metal;

// Must match FrameUniforms / ObjectUniforms in MetalRenderer.swift (SIMD4-only layout).
struct FrameUniforms {
    float4x4 viewProj;
    float4   cameraPos;   // xyz
    float4   keyDir;      // xyz = direction TO the key light, w = intensity
    float4   fillDir;     // xyz = direction TO the fill light, w = intensity
    float4   shadowDir;   // xyz = direction light travels, w = shadow-plane Z
    float4   params;      // x = background brightness, z = hand-shadow opacity
    float4   misc;        // x = leather tile size, y = leather Z, z = case radius
};

struct ObjectUniforms {
    float4x4 model;
    float4   material;    // x = material id
};

float3 studioEnvironment(float3 dir, float roughness);
float3 studioDiffuse(float3 n);
float3 shadePBR(float3 N, float3 V, float3 albedo, float metallic, float roughness,
                float occlusion, constant FrameUniforms &f);
float3 toneMapACES(float3 c);

#endif
