// The slow parts of building the land: rain wearing down the mountains, and how much sun and sky
// reaches each point through the trees. Built by tools/build.sh against Embree 4.
#include <embree4/rtcore.h>
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <random>
#include <vector>

extern "C" {

// --- rain: droplets run downhill, pick up earth where they are fast and drop it where they slow.

void rain(float *h, int n, float cell, int drops, unsigned seed) {
    std::mt19937 rng(seed);
    std::uniform_real_distribution<float> u(0.f, 1.f);
    const int R = 2;
    std::vector<int> off;
    std::vector<float> weight;
    float total = 0;
    for (int y = -R; y <= R; y++)
        for (int x = -R; x <= R; x++) {
            float w = std::max(0.f, R + .5f - std::sqrt(float(x * x + y * y)));
            if (w > 0) off.push_back(y * n + x), weight.push_back(w), total += w;
        }
    for (auto &w : weight) w /= total;
    for (int d = 0; d < drops; d++) {
        float x = 3 + u(rng) * (n - 7), y = 3 + u(rng) * (n - 7), dx = 0, dy = 0, speed = 1, water = 1, mud = 0;
        for (int life = 0; life < 64; life++) {
            int i = int(x), j = int(y);
            float a = x - i, b = y - j;
            float *p = h + j * n + i;
            float gx = (p[1] - p[0]) * (1 - b) + (p[n + 1] - p[n]) * b, gy = (p[n] - p[0]) * (1 - a) + (p[n + 1] - p[1]) * a;
            float was = p[0] * (1 - a) * (1 - b) + p[1] * a * (1 - b) + p[n] * (1 - a) * b + p[n + 1] * a * b;
            dx = dx * .1f - gx * .9f, dy = dy * .1f - gy * .9f;
            float len = std::sqrt(dx * dx + dy * dy);
            if (len < 1e-6f) break;
            dx /= len, dy /= len;
            x += dx, y += dy;
            if (x < 3 || y < 3 || x > n - 4 || y > n - 4) break;
            int k = int(x), l = int(y);
            float c = x - k, e = y - l;
            float *q = h + l * n + k;
            float now = q[0] * (1 - c) * (1 - e) + q[1] * c * (1 - e) + q[n] * (1 - c) * e + q[n + 1] * c * e;
            float fall = now - was;
            float carry = std::max(-fall / cell, .02f) * speed * water * 9.f;
            if (mud > carry || fall > 0) {
                float drop = fall > 0 ? std::min(fall, mud) : (mud - carry) * .3f;
                mud -= drop;
                p[0] += drop * (1 - a) * (1 - b), p[1] += drop * a * (1 - b), p[n] += drop * (1 - a) * b, p[n + 1] += drop * a * b;
            } else {
                float take = std::min((carry - mud) * .3f, -fall);
                for (size_t m = 0; m < off.size(); m++) p[off[m]] -= take * weight[m];
                mud += take;
            }
            speed = std::sqrt(std::max(0.f, speed * speed - fall / cell * 4.f));
            speed = std::min(speed, 6.f);
            water *= .985f;
        }
    }
}

// --- light ---------------------------------------------------------------------------------

struct Leaf {
    std::vector<float> uv; // per corner
    std::vector<uint8_t> alpha;
    int w = 0, h = 0;
};
struct World {
    RTCDevice device = nullptr;
    RTCScene scene = nullptr;
    std::vector<RTCScene> models;
    std::vector<Leaf *> leaves;
} world;

static void see_through(const RTCFilterFunctionNArguments *a) {
    // Rays go through the gaps in a card.
    const Leaf *leaf = (const Leaf *)a->geometryUserPtr;
    if (!leaf || !leaf->w) return;
    for (unsigned i = 0; i < a->N; i++) {
        if (a->valid[i] != -1) continue;
        float u = RTCHitN_u(a->hit, a->N, i), v = RTCHitN_v(a->hit, a->N, i);
        const float *t = &leaf->uv[RTCHitN_primID(a->hit, a->N, i) * 6];
        float s = t[0] * (1 - u - v) + t[2] * u + t[4] * v, r = t[1] * (1 - u - v) + t[3] * u + t[5] * v;
        s -= std::floor(s), r -= std::floor(r);
        int x = std::min(leaf->w - 1, int(s * leaf->w)), y = std::min(leaf->h - 1, int(r * leaf->h));
        if (leaf->alpha[y * leaf->w + x] < 100) a->valid[i] = 0;
    }
}

void light_begin() {
    world.device = rtcNewDevice("threads=2");
    world.scene = rtcNewScene(world.device);
}

static void geometry(RTCScene scene, int tris, const float *corners, const float *uv, int w, int h, const uint8_t *alpha) {
    RTCGeometry g = rtcNewGeometry(world.device, RTC_GEOMETRY_TYPE_TRIANGLE);
    float *p = (float *)rtcSetNewGeometryBuffer(g, RTC_BUFFER_TYPE_VERTEX, 0, RTC_FORMAT_FLOAT3, 12, tris * 3);
    memcpy(p, corners, tris * 36);
    unsigned *t = (unsigned *)rtcSetNewGeometryBuffer(g, RTC_BUFFER_TYPE_INDEX, 0, RTC_FORMAT_UINT3, 12, tris);
    for (int i = 0; i < tris * 3; i++) t[i] = i;
    if (w) {
        Leaf *leaf = new Leaf;
        leaf->uv.assign(uv, uv + tris * 6), leaf->alpha.assign(alpha, alpha + size_t(w) * h), leaf->w = w, leaf->h = h;
        world.leaves.push_back(leaf);
        rtcSetGeometryUserData(g, leaf);
        rtcSetGeometryOccludedFilterFunction(g, see_through);
    }
    rtcCommitGeometry(g);
    rtcAttachGeometry(scene, g);
    rtcReleaseGeometry(g);
}

void light_land(int tris, const float *corners) { geometry(world.scene, tris, corners, nullptr, 0, 0, nullptr); }

int light_model() {
    world.models.push_back(rtcNewScene(world.device));
    return int(world.models.size()) - 1;
}
void light_part(int model, int tris, const float *corners, const float *uv, int w, int h, const uint8_t *alpha) {
    geometry(world.models[model], tris, corners, uv, w, h, alpha);
}
void light_place(int model, int count, const float *rows) { // 3x4 row-major each
    rtcCommitScene(world.models[model]);
    for (int i = 0; i < count; i++) {
        RTCGeometry g = rtcNewGeometry(world.device, RTC_GEOMETRY_TYPE_INSTANCE);
        rtcSetGeometryInstancedScene(g, world.models[model]);
        rtcSetGeometryTransform(g, 0, RTC_FORMAT_FLOAT3X4_ROW_MAJOR, rows + i * 12);
        rtcCommitGeometry(g);
        rtcAttachGeometry(world.scene, g);
        rtcReleaseGeometry(g);
    }
}
void light_ready() { rtcCommitScene(world.scene); }

static inline uint32_t mix(uint32_t x) {
    x ^= x >> 16, x *= 0x7feb352dU, x ^= x >> 15, x *= 0x846ca68bU, x ^= x >> 16;
    return x;
}

// Share of the sun's disc (spread in radians) that each point sees. `lift` starts the ray off the surface.
void sun(int n, const float *points, const float *dir, float spread, float lift, int samples, float *out) {
    float s[3] = {dir[0], dir[1], dir[2]}, a[3] = {-s[2], 0, s[0]}, l = std::sqrt(a[0] * a[0] + a[2] * a[2]);
    a[0] /= l, a[2] /= l;
    float b[3] = {s[1] * a[2] - s[2] * a[1], s[2] * a[0] - s[0] * a[2], s[0] * a[1] - s[1] * a[0]};
#pragma omp parallel for schedule(dynamic, 2048)
    for (int i = 0; i < n; i++) {
        RTCOccludedArguments args;
        rtcInitOccludedArguments(&args);
        args.flags = RTC_RAY_QUERY_FLAG_COHERENT;
        uint32_t k = mix(i * 2654435761u + 1);
        int seen = 0;
        for (int j = 0; j < samples; j++) {
            float r = spread * std::sqrt((j + .5f) / samples), t = 2.39996f * j + k * 1.4629e-9f;
            float u = r * std::cos(t), v = r * std::sin(t);
            RTCRay ray;
            ray.org_x = points[i * 3], ray.org_y = points[i * 3 + 1] + lift, ray.org_z = points[i * 3 + 2];
            ray.dir_x = s[0] + a[0] * u + b[0] * v, ray.dir_y = s[1] + a[1] * u + b[1] * v, ray.dir_z = s[2] + a[2] * u + b[2] * v;
            ray.tnear = .01f, ray.tfar = 4000, ray.time = 0, ray.mask = -1, ray.id = 0, ray.flags = 0;
            rtcOccluded1(world.scene, &ray, &args);
            seen += ray.tfar >= 0;
        }
        out[i] = float(seen) / samples;
    }
}

// Share of the sky, weighted towards overhead, that each point sees within `reach`.
void sky(int n, const float *points, float lift, float reach, int samples, float *out) {
#pragma omp parallel for schedule(dynamic, 1024)
    for (int i = 0; i < n; i++) {
        RTCOccludedArguments args;
        rtcInitOccludedArguments(&args);
        uint32_t k = mix(i * 2654435761u + 7);
        int seen = 0;
        for (int j = 0; j < samples; j++) {
            float r = std::sqrt((j + .5f) / samples), t = 2.39996f * j + k * 1.4629e-9f;
            RTCRay ray;
            ray.org_x = points[i * 3], ray.org_y = points[i * 3 + 1] + lift, ray.org_z = points[i * 3 + 2];
            ray.dir_x = r * std::cos(t), ray.dir_y = std::sqrt(std::max(.0004f, 1 - r * r)), ray.dir_z = r * std::sin(t);
            ray.tnear = .01f, ray.tfar = reach, ray.time = 0, ray.mask = -1, ray.id = 0, ray.flags = 0;
            rtcOccluded1(world.scene, &ray, &args);
            seen += ray.tfar >= 0;
        }
        out[i] = float(seen) / samples;
    }
}

// How much of what lies in front of a surface is open: upwards as far as `reach`, and downwards only close by.
void facing(int n, const float *points, const float *normals, float reach, float near, int samples, float *out) {
#pragma omp parallel for schedule(dynamic, 1024)
    for (int i = 0; i < n; i++) {
        RTCOccludedArguments args;
        rtcInitOccludedArguments(&args);
        const float *m = normals + i * 3, *p = points + i * 3;
        float a[3], b[3], l;
        if (std::fabs(m[1]) < .9f) a[0] = m[2], a[1] = 0, a[2] = -m[0];
        else a[0] = 0, a[1] = -m[2], a[2] = m[1];
        l = std::sqrt(a[0] * a[0] + a[1] * a[1] + a[2] * a[2]);
        a[0] /= l, a[1] /= l, a[2] /= l;
        b[0] = m[1] * a[2] - m[2] * a[1], b[1] = m[2] * a[0] - m[0] * a[2], b[2] = m[0] * a[1] - m[1] * a[0];
        uint32_t k = mix(i * 2654435761u + 11);
        float seen = 0;
        for (int j = 0; j < samples; j++) {
            float r = std::sqrt((j + .5f) / samples), t = 2.39996f * j + k * 1.4629e-9f;
            float u = r * std::cos(t), v = r * std::sin(t), w = std::sqrt(std::max(.0004f, 1 - r * r));
            RTCRay ray;
            ray.org_x = p[0], ray.org_y = p[1], ray.org_z = p[2];
            ray.dir_x = m[0] * w + a[0] * u + b[0] * v, ray.dir_y = m[1] * w + a[1] * u + b[1] * v, ray.dir_z = m[2] * w + a[2] * u + b[2] * v;
            ray.tnear = .004f, ray.tfar = ray.dir_y > 0 ? reach : near, ray.time = 0, ray.mask = -1, ray.id = 0, ray.flags = 0;
            rtcOccluded1(world.scene, &ray, &args);
            seen += ray.tfar >= 0;
        }
        out[i] = seen / samples;
    }
}

// Which spot of a surface each texel of its light map shows. `uv` is in texels, three corners a triangle. Texels just
// outside a triangle take its nearest edge, so that light does not bleed in at the seams.
void texels(int tris, const float *uv, const float *pos, const float *nor, int w, int h, float *at, float *up, float *off) {
    for (int i = 0; i < w * h; i++) off[i] = 1e9f;
    for (int t = 0; t < tris; t++) {
        const float *u = uv + t * 6, *p = pos + t * 9, *n = nor + t * 9;
        float x0 = std::min({u[0], u[2], u[4]}), x1 = std::max({u[0], u[2], u[4]}), y0 = std::min({u[1], u[3], u[5]}), y1 = std::max({u[1], u[3], u[5]});
        const float R = 1.6f;
        for (int y = std::max(0, int(y0 - R)); y <= std::min(h - 1, int(y1 + R)); y++)
            for (int x = std::max(0, int(x0 - R)); x <= std::min(w - 1, int(x1 + R)); x++) {
                float q[2] = {x + .5f, y + .5f}, best = 1e9f, c[3] = {1, 0, 0};
                float d = (u[2] - u[0]) * (u[5] - u[1]) - (u[4] - u[0]) * (u[3] - u[1]);
                if (std::fabs(d) > 1e-9f) {
                    float b1 = ((q[0] - u[0]) * (u[5] - u[1]) - (u[4] - u[0]) * (q[1] - u[1])) / d;
                    float b2 = ((u[2] - u[0]) * (q[1] - u[1]) - (q[0] - u[0]) * (u[3] - u[1])) / d;
                    if (b1 >= 0 && b2 >= 0 && b1 + b2 <= 1) best = 0, c[0] = 1 - b1 - b2, c[1] = b1, c[2] = b2;
                }
                if (best > 0)
                    for (int e = 0; e < 3; e++) {
                        const float *a = u + e * 2, *b = u + (e + 1) % 3 * 2;
                        float ex = b[0] - a[0], ey = b[1] - a[1], s = ((q[0] - a[0]) * ex + (q[1] - a[1]) * ey) / std::max(1e-9f, ex * ex + ey * ey);
                        s = std::min(1.f, std::max(0.f, s));
                        float dx = a[0] + ex * s - q[0], dy = a[1] + ey * s - q[1], l = std::sqrt(dx * dx + dy * dy);
                        if (l < best) best = l, c[e] = 1 - s, c[(e + 1) % 3] = s, c[(e + 2) % 3] = 0;
                    }
                int k = y * w + x;
                if (best > R || best >= off[k]) continue;
                off[k] = best;
                for (int j = 0; j < 3; j++) at[k * 3 + j] = p[j] * c[0] + p[3 + j] * c[1] + p[6 + j] * c[2], up[k * 3 + j] = n[j] * c[0] + n[3 + j] * c[1] + n[6 + j] * c[2];
            }
    }
}
}
