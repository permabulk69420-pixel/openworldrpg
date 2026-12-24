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

// --- fire, candles and windows ------------------------------------------------------------

struct Room {
    RTCScene scene = nullptr;
    std::vector<float> paint; // the colour of each triangle, for what light does after it has struck it
} room;

void room_begin(int tris, const float *corners, const float *paint) {
    if (!world.device) world.device = rtcNewDevice("threads=2");
    if (room.scene) rtcReleaseScene(room.scene);
    room.scene = rtcNewScene(world.device);
    geometry(room.scene, tris, corners, nullptr, 0, 0, nullptr);
    room.paint.assign(paint, paint + size_t(tris) * 3);
    rtcCommitScene(room.scene);
}

struct Lamp { // a flame: a ball of radius a[0]. A window: a sheet from its middle by a and b, shining along `way`
    float kind, at[3], a[3], b[3], light[3], pad[3];
};
struct Dice {
    uint32_t k;
    float operator()() { return ((k = mix(k + 0x9e3779b9U)) >> 8) * (1.f / 16777216.f); }
};

static inline float dot3(const float *a, const float *b) { return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]; }

// The light that one lamp, picked by how much it can matter here, sends to a spot.
static void from_lamps(const float *p, const float *m, int count, const Lamp *lamps, const float *way, const float *wide, Dice &dice, float *add, const float *through) {
    float sum = 0, part[256];
    count = std::min(count, 256);
    for (int i = 0; i < count; i++) {
        const Lamp &l = lamps[i];
        float d[3] = {l.at[0] - p[0], l.at[1] - p[1], l.at[2] - p[2]}, far = std::max(.02f, dot3(d, d)), root = std::sqrt(far);
        float face = dot3(d, m) / root, reach = l.kind > .5f ? std::sqrt(wide[i]) * .5f / root : l.a[0] / root;
        float back = l.kind > .5f ? -dot3(d, way + i * 3) / root : 1;
        float much = (l.light[0] + l.light[1] + l.light[2]) * (l.kind > .5f ? wide[i] * std::max(0.f, back + reach) : 1.f) * std::max(0.f, face + reach) / far;
        part[i] = much, sum += much;
    }
    if (sum <= 0) return;
    float pick = dice() * sum;
    int i = 0;
    while (i < count - 1 && (pick -= part[i]) > 0) i++;
    if (part[i] <= 0) return;
    const Lamp &l = lamps[i];
    float q[3];
    if (l.kind > .5f) {
        float u = dice() * 2 - 1, v = dice() * 2 - 1;
        for (int k = 0; k < 3; k++) q[k] = l.at[k] + l.a[k] * u + l.b[k] * v;
    } else {
        do q[0] = dice() * 2 - 1, q[1] = dice() * 2 - 1, q[2] = dice() * 2 - 1;
        while (dot3(q, q) > 1);
        for (int k = 0; k < 3; k++) q[k] = l.at[k] + q[k] * l.a[0];
    }
    float d[3] = {q[0] - p[0], q[1] - p[1], q[2] - p[2]}, far = dot3(d, d), root = std::sqrt(far);
    if (root < 1e-4f) return;
    d[0] /= root, d[1] /= root, d[2] /= root;
    float face = dot3(d, m);
    if (face <= 0) return;
    float much = face / std::max(far, .003f) * sum / part[i];
    if (l.kind > .5f) {
        float back = -dot3(d, way + i * 3);
        if (back <= 0) return;
        much *= back * wide[i];
    }
    RTCOccludedArguments args;
    rtcInitOccludedArguments(&args);
    RTCRay ray;
    ray.org_x = p[0], ray.org_y = p[1], ray.org_z = p[2], ray.dir_x = d[0], ray.dir_y = d[1], ray.dir_z = d[2];
    ray.tnear = .003f, ray.tfar = root - .012f, ray.time = 0, ray.mask = -1, ray.id = 0, ray.flags = 0;
    if (ray.tfar > ray.tnear) {
        rtcOccluded1(room.scene, &ray, &args);
        if (ray.tfar < 0) return;
    }
    for (int k = 0; k < 3; k++) add[k] += through[k] * l.light[k] * much;
}

// What windows and lanterns throw on the town at night, straight and with no colour: each one near enough is asked in turn.
// It fades a little more slowly than light does, as it seems to an eye that is used to the dark. `reach` is where it ends.
void lamps(int n, const float *points, const float *normals, int count, const float *lamps_, float reach, int samples, float *out) {
    const Lamp *lamps = (const Lamp *)lamps_;
#pragma omp parallel for schedule(dynamic, 512)
    for (int i = 0; i < n; i++) {
        const float *p = points + i * 3, *m = normals + i * 3;
        RTCOccludedArguments args;
        rtcInitOccludedArguments(&args);
        Dice dice{mix(i * 2654435761u + 5)};
        float sum = 0;
        for (int j = 0; j < count; j++) {
            const Lamp &l = lamps[j];
            float d[3] = {l.at[0] - p[0], l.at[1] - p[1], l.at[2] - p[2]}, far = dot3(d, d);
            if (far > reach * reach) continue;
            float way[3], wide = 1, root = std::sqrt(far), size = l.a[0];
            if (l.kind > .5f) {
                way[0] = l.a[1] * l.b[2] - l.a[2] * l.b[1], way[1] = l.a[2] * l.b[0] - l.a[0] * l.b[2], way[2] = l.a[0] * l.b[1] - l.a[1] * l.b[0];
                float c = std::sqrt(dot3(way, way));
                wide = 4 * c, size = std::sqrt(c);
                for (int k = 0; k < 3; k++) way[k] /= c;
                if (-dot3(d, way) < -.05f) continue;
            }
            if (dot3(d, m) < -size) continue;
            float edge = 1 - far / (reach * reach), got = 0;
            for (int s = 0; s < samples; s++) {
                float q[3];
                if (l.kind > .5f) {
                    float u = ((s + dice()) / samples) * 2 - 1, v = dice() * 2 - 1;
                    for (int k = 0; k < 3; k++) q[k] = l.at[k] + l.a[k] * u + l.b[k] * v;
                } else {
                    do q[0] = dice() * 2 - 1, q[1] = dice() * 2 - 1, q[2] = dice() * 2 - 1;
                    while (dot3(q, q) > 1);
                    for (int k = 0; k < 3; k++) q[k] = l.at[k] + q[k] * l.a[0] * .6f;
                }
                float e[3] = {q[0] - p[0], q[1] - p[1], q[2] - p[2]}, r = std::sqrt(dot3(e, e));
                if (r < 1e-3f) continue;
                for (int k = 0; k < 3; k++) e[k] /= r;
                float face = dot3(e, m);
                if (face <= 0) continue;
                float much = face / (.25f + std::pow(r, 1.65f));
                if (l.kind > .5f) much *= std::max(0.f, -dot3(e, way)) * wide;
                if (much <= 0) continue;
                RTCRay ray;
                ray.org_x = p[0], ray.org_y = p[1], ray.org_z = p[2], ray.dir_x = e[0], ray.dir_y = e[1], ray.dir_z = e[2];
                ray.tnear = .003f, ray.tfar = r - (l.kind > .5f ? .01f : l.a[0]), ray.time = 0, ray.mask = -1, ray.id = 0, ray.flags = 0;
                if (ray.tfar > ray.tnear) {
                    rtcOccluded1(world.scene, &ray, &args);
                    if (ray.tfar < 0) continue;
                }
                got += much;
            }
            sum += l.light[0] * got / samples * edge * edge;
        }
        out[i] = sum;
    }
}

// How much light of each colour reaches each spot from the lamps, straight and off the walls.
void room_light(int n, const float *points, const float *normals, int count, const float *lamps_, int samples, int bounces, unsigned seed, float *out) {
    const Lamp *lamps = (const Lamp *)lamps_;
    std::vector<float> way(count * 3), wide(count);
    for (int i = 0; i < count; i++) {
        const float *a = lamps[i].a, *b = lamps[i].b;
        float c[3] = {a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]}, l = std::sqrt(dot3(c, c));
        wide[i] = 4 * l;
        for (int k = 0; k < 3; k++) way[i * 3 + k] = l > 0 ? c[k] / l : 0;
    }
#pragma omp parallel for schedule(dynamic, 256)
    for (int i = 0; i < n; i++) {
        float sum[3] = {0, 0, 0};
        Dice dice{mix(i * 2654435761u + seed)};
        for (int j = 0; j < samples; j++) {
            float p[3] = {points[i * 3], points[i * 3 + 1], points[i * 3 + 2]}, m[3] = {normals[i * 3], normals[i * 3 + 1], normals[i * 3 + 2]}, through[3] = {1, 1, 1};
            for (int k = 0;; k++) {
                from_lamps(p, m, count, lamps, way.data(), wide.data(), dice, sum, through);
                if (k == bounces) break;
                float a[3], b[3], l;
                if (std::fabs(m[1]) < .9f) a[0] = m[2], a[1] = 0, a[2] = -m[0];
                else a[0] = 0, a[1] = -m[2], a[2] = m[1];
                l = std::sqrt(dot3(a, a));
                a[0] /= l, a[1] /= l, a[2] /= l;
                b[0] = m[1] * a[2] - m[2] * a[1], b[1] = m[2] * a[0] - m[0] * a[2], b[2] = m[0] * a[1] - m[1] * a[0];
                float r = std::sqrt(k == 0 ? (j + dice()) / samples : dice()), t = 6.2831853f * dice(), u = r * std::cos(t), v = r * std::sin(t), w = std::sqrt(std::max(0.f, 1 - r * r));
                RTCIntersectArguments args;
                rtcInitIntersectArguments(&args);
                RTCRayHit h;
                h.ray.org_x = p[0], h.ray.org_y = p[1], h.ray.org_z = p[2];
                h.ray.dir_x = m[0] * w + a[0] * u + b[0] * v, h.ray.dir_y = m[1] * w + a[1] * u + b[1] * v, h.ray.dir_z = m[2] * w + a[2] * u + b[2] * v;
                h.ray.tnear = .003f, h.ray.tfar = 60, h.ray.time = 0, h.ray.mask = -1, h.ray.id = 0, h.ray.flags = 0;
                h.hit.geomID = RTC_INVALID_GEOMETRY_ID, h.hit.instID[0] = RTC_INVALID_GEOMETRY_ID;
                rtcIntersect1(room.scene, &h, &args);
                if (h.hit.geomID == RTC_INVALID_GEOMETRY_ID) break;
                float g[3] = {h.hit.Ng_x, h.hit.Ng_y, h.hit.Ng_z};
                l = std::sqrt(dot3(g, g));
                if (l < 1e-12f) break;
                float turn = g[0] * h.ray.dir_x + g[1] * h.ray.dir_y + g[2] * h.ray.dir_z > 0 ? -1 / l : 1 / l;
                for (int c = 0; c < 3; c++) m[c] = g[c] * turn, through[c] *= room.paint[h.hit.primID * 3 + c];
                p[0] += h.ray.dir_x * h.ray.tfar + m[0] * .002f, p[1] += h.ray.dir_y * h.ray.tfar + m[1] * .002f, p[2] += h.ray.dir_z * h.ray.tfar + m[2] * .002f;
            }
        }
        for (int c = 0; c < 3; c++) out[i * 3 + c] = sum[c] / samples;
    }
}

// Calm the grain of a baked map: each texel becomes the mean of its neighbours on the same piece of surface.
void calm(int w, int h, int deep, const uint8_t *used, const float *at, const float *up, float reach, int wide, float *map) {
    std::vector<float> was(map, map + size_t(w) * h * deep);
#pragma omp parallel for schedule(dynamic, 16)
    for (int y = 0; y < h; y++)
        for (int x = 0; x < w; x++) {
            int k = y * w + x;
            if (!used[k]) continue;
            float sum[8] = {0}, all = 0;
            for (int v = std::max(0, y - wide); v <= std::min(h - 1, y + wide); v++)
                for (int u = std::max(0, x - wide); u <= std::min(w - 1, x + wide); u++) {
                    int l = v * w + u;
                    if (!used[l]) continue;
                    float d[3] = {at[l * 3] - at[k * 3], at[l * 3 + 1] - at[k * 3 + 1], at[l * 3 + 2] - at[k * 3 + 2]};
                    float far = dot3(d, d) / (reach * reach), same = dot3(up + l * 3, up + k * 3);
                    if (far > 4 || same < .8f) continue;
                    float off = std::fabs(dot3(d, up + k * 3)) / reach;
                    float much = std::exp(-far * 1.5f - off * off * 30) * (same - .8f) * 5;
                    for (int c = 0; c < deep; c++) sum[c] += was[l * deep + c] * much;
                    all += much;
                }
            if (all > 0)
                for (int c = 0; c < deep; c++) map[k * deep + c] = sum[c] / all;
        }
}
}
