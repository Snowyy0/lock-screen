#include <metal_stdlib>
#include "Lighting.h"
using namespace metal;

struct VertexIn {
    float3 position [[attribute(0)]];
    float3 normal   [[attribute(1)]];
    float2 uv       [[attribute(2)]];
};

struct VertexOut {
    float4 position [[position]];
    float3 world;
    float3 normal;
    float2 uv;
};

vertex VertexOut watch_vertex(VertexIn in [[stage_in]],
                              constant FrameUniforms &f [[buffer(1)]],
                              constant ObjectUniforms &o [[buffer(2)]]) {
    float4 w = o.model * float4(in.position, 1.0);
    VertexOut out;
    out.position = f.viewProj * w;
    out.world = w.xyz;
    out.normal = normalize((o.model * float4(in.normal, 0.0)).xyz);
    out.uv = in.uv;
    return out;
}

static float hash21(float2 p) {
    p = fract(p * float2(123.34, 456.21));
    p += dot(p, p + 45.32);
    return fract(p.x * p.y);
}

// Material ids (must match export_metal() in create_watch.py)
constant int MAT_STEEL = 0;
constant int MAT_DIAL = 1;
constant int MAT_INK = 2;
constant int MAT_BLUE = 3;
constant int MAT_LEATHER = 4;
constant int MAT_LUME = 5;

fragment float4 watch_fragment(VertexOut in [[stage_in]],
                               bool frontFacing [[front_facing]],
                               constant FrameUniforms &f [[buffer(1)]],
                               constant ObjectUniforms &o [[buffer(2)]],
                               texture2d<float> leatherAlbedo [[texture(0)]],
                               texture2d<float> leatherNormal [[texture(1)]],
                               texture2d<float> leatherRough  [[texture(2)]],
                               sampler samp [[sampler(0)]]) {
    int mat = int(o.material.x + 0.5);
    if (mat == MAT_LEATHER) {                         // plain white studio background
        float v = 1.0 - 0.05 * smoothstep(1.5, 6.0, length(in.world.xy));
        return float4(float3(min(0.985 * v * f.params.x, 1.0)), 1.0);
    }
    float3 N = normalize(in.normal);
    if (!frontFacing) N = -N;
    float3 V = normalize(f.cameraPos.xyz - in.world);
    float3 albedo = float3(0.8);
    float metallic = 0.0, rough = 0.5, ao = 1.0;
    float r = length(in.world.xy);

    if (mat == MAT_STEEL) {
        albedo = float3(0.80, 0.81, 0.83);
        metallic = 1.0; rough = 0.17;           // silver aluminium
        // fine concentric machining on the bezel faces
        if (in.world.z > 0.05 && r > 1.02 && r < 1.34) {
            float g = sin(r * 1400.0);
            rough += 0.05 * (g * 0.5 + 0.5);
            float2 radial = in.world.xy / max(r, 1e-4);
            N = normalize(N + float3(radial * g * 0.025, 0.0));
        }
    } else if (mat == MAT_DIAL) {
        albedo = float3(0.88, 0.88, 0.86);          // white dial (linear)
        rough = 0.62;
        float n = hash21(floor(in.world.xy * 900.0));
        albedo *= 0.97 + 0.05 * n;                  // subtle fine grain
        N = normalize(N + float3((n - 0.5) * 0.04, (hash21(in.world.yx * 777.0) - 0.5) * 0.04, 0.0));
        ao = 0.96 + 0.04 * (1.0 - smoothstep(0.93, 1.02, r));   // darker towards the bezel
    } else if (mat == MAT_INK) {
        albedo = float3(0.010, 0.010, 0.012);
        rough = 0.38;
    } else if (mat == MAT_BLUE) {
        albedo = float3(0.060, 0.150, 0.470);        // tempered blue steel
        metallic = 1.0; rough = 0.20;
    } else if (mat == MAT_LUME) {
        albedo = float3(0.90, 0.91, 0.88);           // lume inlay (white)
        rough = 0.45;
    } else {                                         // leather
        float2 uv = in.world.xy / f.misc.x;
        albedo = leatherAlbedo.sample(samp, uv).rgb * f.params.x;
        float3 nm = leatherNormal.sample(samp, uv).xyz * 2.0 - 1.0;
        N = normalize(float3(nm.xy * 0.9, max(nm.z, 0.2)));
        rough = leatherRough.sample(samp, uv).r;
        // contact shadow + soft cast shadow of the case, and a gentle vignette
        float2 sh = in.world.xy + f.shadowDir.xy * 0.45;
        float cast = 1.0 - 0.55 * (1.0 - smoothstep(1.25, 2.0, length(sh)));
        float contact = 0.55 + 0.45 * smoothstep(1.36, 1.75, r);
        float vig = 1.0 - 0.38 * smoothstep(1.6, 5.2, r);
        ao = cast * contact * vig;
    }

    if (mat == MAT_DIAL || mat == MAT_LUME) {          // printed-white surfaces: stay clean white, not grey
        float lit = shadePBR(N, V, float3(1.0), 0.0, 0.6, 1.0, f).g;
        float3 w = float3(0.975 + 0.025 * saturate(lit));
        if (mat == MAT_DIAL) w *= ao;                  // faint darkening towards the dial edge only
        return float4(saturate(w), 1.0);
    }
    float3 c = shadePBR(N, V, albedo, metallic, rough, 1.0, f);
    c = toneMapACES(c);
    c = pow(c, float3(1.0 / 2.2));
    return float4(c, 1.0);
}

// ---- planar hand shadows on the dial ---------------------------------------
struct ShadowOut { float4 position [[position]]; };

vertex ShadowOut shadow_vertex(VertexIn in [[stage_in]],
                               constant FrameUniforms &f [[buffer(1)]],
                               constant ObjectUniforms &o [[buffer(2)]]) {
    float3 w = (o.model * float4(in.position, 1.0)).xyz;
    float3 L = normalize(f.shadowDir.xyz);
    float t = (f.shadowDir.w - w.z) / L.z;
    float3 p = w + L * t;
    ShadowOut out;
    out.position = f.viewProj * float4(p, 1.0);
    return out;
}

fragment float4 shadow_fragment(ShadowOut in [[stage_in]],
                                constant FrameUniforms &f [[buffer(1)]]) {
    return float4(0.0, 0.0, 0.0, f.params.z);
}
