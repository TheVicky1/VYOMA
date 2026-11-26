import { MOON_RADIUS } from "./camera-rig.js";

/**
 * VYOMA — High-Fidelity 3D Planetary Sphere Geometry & Authentic NASA Earth Shaders
 *
 * Generates an equirectangular 3D planetary sphere (200 x 120 segments = 24,321 vertices):
 * - u = 0.5 corresponds to 0 deg central meridian (+Z axis)
 * - v = 0.0 corresponds to +90 deg North Pole (+Y axis)
 * - v = 1.0 corresponds to -90 deg South Pole (-Y axis)
 *
 * Primary geographical focal point: Indian Subcontinent (22 deg N, 79 deg E).
 */
export function buildLunarSphereGeometry(
  lonSegments = 200,
  latSegments = 120
) {
  const vertexCount = (latSegments + 1) * (lonSegments + 1);
  if (vertexCount > 65535) {
    throw new Error("Vertex count exceeds Uint16 index buffer limit.");
  }

  const positions = new Float32Array(vertexCount * 3);
  const uvs = new Float32Array(vertexCount * 2);
  const indices = new Uint16Array(latSegments * lonSegments * 6);

  let vOffset = 0;
  let uvOffset = 0;

  for (let lat = 0; lat <= latSegments; lat++) {
    const v = lat / latSegments;
    const theta = v * Math.PI;
    const sinTheta = Math.sin(theta);
    const cosTheta = Math.cos(theta);

    for (let lon = 0; lon <= lonSegments; lon++) {
      const u = lon / lonSegments;
      const lonRad = (u - 0.5) * 2.0 * Math.PI;

      const x = MOON_RADIUS * sinTheta * Math.sin(lonRad);
      const y = MOON_RADIUS * cosTheta;
      const z = MOON_RADIUS * sinTheta * Math.cos(lonRad);

      positions[vOffset++] = x;
      positions[vOffset++] = y;
      positions[vOffset++] = z;

      uvs[uvOffset++] = u;
      uvs[uvOffset++] = v;
    }
  }

  let idxOffset = 0;
  const stride = lonSegments + 1;
  for (let lat = 0; lat < latSegments; lat++) {
    for (let lon = 0; lon < lonSegments; lon++) {
      const a = lat * stride + lon;
      const b = a + stride;
      const c = a + 1;
      const d = b + 1;

      indices[idxOffset++] = a;
      indices[idxOffset++] = b;
      indices[idxOffset++] = c;

      indices[idxOffset++] = c;
      indices[idxOffset++] = b;
      indices[idxOffset++] = d;
    }
  }

  return { positions, uvs, indices };
}

export const buildEarthSphereGeometry = buildLunarSphereGeometry;

export const LUNAR_VERTEX_SHADER = `
attribute vec3 aPosition;
attribute vec2 aUv;

uniform mat4 uViewProj;
uniform float uMoonRotX;
uniform float uMoonRotY;
uniform sampler2D uReliefMap;

varying vec3 vObjNormal;
varying vec3 vWorldPos;
varying vec3 vWorldNormal;
varying vec2 vUv;

vec3 rotateEarth(vec3 p, float rx, float ry) {
  float cy = cos(ry);
  float sy = sin(ry);
  vec3 py = vec3(cy * p.x + sy * p.z, p.y, -sy * p.x + cy * p.z);

  float cx = cos(rx);
  float sx = sin(rx);
  return vec3(py.x, cx * py.y - sx * py.z, sx * py.y + cx * py.z);
}

void main() {
  float elevation = texture2D(uReliefMap, aUv).b;
  float displacement = elevation * 0.0035;
  vec3 displacedObj = aPosition * (1.0 + displacement);

  vObjNormal = normalize(aPosition);
  vUv = aUv;
  vWorldPos = rotateEarth(displacedObj, uMoonRotX, uMoonRotY);
  vWorldNormal = normalize(rotateEarth(aPosition, uMoonRotX, uMoonRotY));

  gl_Position = uViewProj * vec4(vWorldPos, 1.0);
}
`;

export const EARTH_VERTEX_SHADER = LUNAR_VERTEX_SHADER;

export const LUNAR_FRAGMENT_SHADER = `
precision highp float;

varying vec3 vObjNormal;
varying vec3 vWorldPos;
varying vec3 vWorldNormal;
varying vec2 vUv;

uniform sampler2D uGlobalColorMap;
uniform sampler2D uReliefMap;
uniform sampler2D uLod1ColorMap;
uniform sampler2D uLod2ColorMap;

uniform vec3 uCamPos;
uniform vec3 uSunDir;
uniform float uMoonRotX;
uniform float uMoonRotY;
uniform float uLod1Weight;
uniform float uLod2Weight;
uniform float uNormalReliefScale;

float computeWindowFeather(vec2 localUv, float margin) {
  if (localUv.x <= 0.001 || localUv.x >= 0.999 || localUv.y <= 0.001 || localUv.y >= 0.999) {
    return 0.0;
  }
  vec2 d = min(localUv, 1.0 - localUv);
  vec2 w = smoothstep(vec2(0.0), vec2(margin), d);
  return w.x * w.y;
}

void main() {
  vec3 N = normalize(vWorldNormal);
  vec3 V = normalize(uCamPos - vWorldPos);
  vec3 L = normalize(uSunDir);

  float NdotV = max(0.0, dot(N, V));
  float NdotL = dot(N, L);

  // 1. Authentic NASA Black Marble nighttime albedo
  vec3 albedo = texture2D(uGlobalColorMap, vUv).rgb;

  // 2. Regional LOD 1 (India & South Asia Basin: u in [0.594444, 0.844444], v in [0.252778, 0.502778])
  vec2 lod1Uv = (vUv - vec2(0.594444, 0.252778)) / vec2(0.250, 0.250);
  float lod1Mask = computeWindowFeather(lod1Uv, 0.12) * uLod1Weight;
  if (lod1Mask > 0.001) {
    vec2 clampedLod1Uv = clamp(lod1Uv, 0.001, 0.999);
    vec3 lod1Color = texture2D(uLod1ColorMap, clampedLod1Uv).rgb;
    albedo = mix(albedo, lod1Color, lod1Mask);
  }

  // 3. Close LOD 2 (Subcontinent Core: u in [0.656944, 0.781944], v in [0.315278, 0.440278])
  vec2 lod2Uv = (vUv - vec2(0.656944, 0.315278)) / vec2(0.125, 0.125);
  float lod2Mask = computeWindowFeather(lod2Uv, 0.12) * uLod2Weight;
  if (lod2Mask > 0.001) {
    vec2 clampedLod2Uv = clamp(lod2Uv, 0.001, 0.999);
    vec3 lod2Color = texture2D(uLod2ColorMap, clampedLod2Uv).rgb;
    albedo = mix(albedo, lod2Color, lod2Mask);
  }

  // 4. Sample Relief & Atmospheric Clouds
  vec3 reliefData = texture2D(uReliefMap, vUv).rgb;
  float oceanMask = reliefData.r; // 1.0 ocean, 0.0 land
  float cloudMask = reliefData.g; // genuine NASA clouds

  // 5. Authentic Natural Earth Surface
  vec3 surface = albedo;

  // Subtle clouds over dark oceans/land catching faint ambient light
  vec3 cloudColor = vec3(0.06, 0.09, 0.15) + albedo * 0.25;
  surface = mix(surface, cloudColor, cloudMask * 0.35);

  // Faint specular sheen on oceans where celestial glance occurs
  vec3 H = normalize(L + V);
  float spec = pow(max(0.0, dot(N, H)), 32.0) * oceanMask * 0.18;
  surface += vec3(0.10, 0.18, 0.32) * spec;

  // 6. Delicate, restrained atmospheric airglow (authentic NASA Black Marble look)
  // Whisper-thin along the extreme grazing limb, fading naturally into deep space
  float fresnel = 1.0 - NdotV;
  float limbHalo = pow(fresnel, 6.5);
  float sunFacing = smoothstep(-0.25, 0.65, NdotL);
  vec3 airglowColor = mix(vec3(0.03, 0.08, 0.18), vec3(0.16, 0.38, 0.68), sunFacing);
  surface += airglowColor * (limbHalo * 0.45);

  // Soft edge anti-aliasing against the void of space
  float sphereEdge = smoothstep(0.00, 0.035, NdotV);
  surface *= sphereEdge;

  gl_FragColor = vec4(surface, 1.0);
}
`;

export const EARTH_FRAGMENT_SHADER = LUNAR_FRAGMENT_SHADER;
