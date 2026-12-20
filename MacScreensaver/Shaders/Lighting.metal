// Physically based shading with a procedural "photo studio" environment:
// soft boxes reflected by the polished metal, no HDR texture needed.
#include <metal_stdlib>
#include "Lighting.h"
using namespace metal;

static float softBox(float3 d, float3 centre, float angularRadius, float softness) {
    float a = dot(d, normalize(centre));
    float c = cos(angularRadius);
    return smoothstep(c - softness, c + softness * 0.25, a);
}

float3 studioEnvironment(float3 d, float roughness) {
    float soft = 0.015 + roughness * 0.55;
    // ambient dome: brighter overhead, darker towards the horizon
    float up = saturate(d.z);
    float3 col = float3(0.50, 0.53, 0.58) * (0.035 + 0.16 * up * up);
    col += float3(0.02, 0.03, 0.05) * saturate(-d.z) ;
    // key soft box (upper left), warm
    col += float3(1.00, 0.95, 0.88) * 5.5 * softBox(d, float3(-0.50, 0.55, 0.62), 0.42, soft);
    // long strip box (right), cool
    col += float3(0.85, 0.92, 1.00) * 3.2 * softBox(d, float3(0.85, 0.10, 0.45), 0.22, soft);
    // small overhead fill
    col += float3(1.0) * 1.6 * softBox(d, float3(0.05, -0.25, 1.0), 0.30, soft);
    // low rim card
    col += float3(0.9, 0.95, 1.0) * 1.8 * softBox(d, float3(0.2, -0.9, 0.25), 0.28, soft);
    return col;
}

float3 studioDiffuse(float3 n) {
    float up = n.z * 0.5 + 0.5;
    float3 amb = mix(float3(0.05, 0.06, 0.08), float3(0.42, 0.44, 0.48), up);
    // fold in the big soft boxes as broad lobes
    amb += float3(1.0, 0.96, 0.9) * 0.45 * saturate(dot(n, normalize(float3(-0.50, 0.55, 0.62))) * 0.5 + 0.5);
    return amb * 0.55;
}

static float D_GGX(float NdotH, float a) {
    float a2 = a * a;
    float d = NdotH * NdotH * (a2 - 1.0) + 1.0;
    return a2 / (M_PI_F * d * d + 1e-6);
}

static float G_Schlick(float NdotX, float rough) {
    float k = (rough + 1.0) * (rough + 1.0) / 8.0;
    return NdotX / (NdotX * (1.0 - k) + k);
}

static float3 directLight(float3 N, float3 V, float3 L, float3 radiance, float3 albedo,
                          float metallic, float rough, float3 F0) {
    float NdotL = saturate(dot(N, L));
    if (NdotL <= 0.0) return float3(0);
    float3 H = normalize(V + L);
    float NdotV = max(dot(N, V), 1e-3);
    float NdotH = saturate(dot(N, H));
    float VdotH = saturate(dot(V, H));
    float a = rough * rough;
    float3 F = F0 + (1.0 - F0) * pow(1.0 - VdotH, 5.0);
    float G = G_Schlick(NdotV, rough) * G_Schlick(NdotL, rough);
    float3 spec = D_GGX(NdotH, a) * G * F / (4.0 * NdotV * NdotL + 1e-4);
    float3 kd = (1.0 - F) * (1.0 - metallic);
    return (kd * albedo / M_PI_F + spec) * radiance * NdotL;
}

float3 shadePBR(float3 N, float3 V, float3 albedo, float metallic, float roughness,
                float occlusion, constant FrameUniforms &f) {
    roughness = clamp(roughness, 0.06, 1.0);
    float3 F0 = mix(float3(0.04), albedo, metallic);
    float NdotV = max(dot(N, V), 1e-3);

    float3 col = directLight(N, V, normalize(f.keyDir.xyz), float3(1.0, 0.96, 0.90) * f.keyDir.w,
                             albedo, metallic, roughness, F0);
    col += directLight(N, V, normalize(f.fillDir.xyz), float3(0.85, 0.92, 1.0) * f.fillDir.w,
                       albedo, metallic, roughness, F0);

    // image based part
    float3 R = reflect(-V, N);
    float3 Fr = F0 + (max(float3(1.0 - roughness), F0) - F0) * pow(1.0 - NdotV, 5.0);
    float3 spec = studioEnvironment(R, roughness) * Fr;
    float3 diff = studioDiffuse(N) * albedo * (1.0 - metallic) * (1.0 - Fr);
    col += (spec + diff) * occlusion;
    return col;
}

float3 toneMapACES(float3 x) {
    return saturate((x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14));
}
