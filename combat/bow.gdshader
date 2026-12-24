shader_type spatial;
render_mode unshaded, fog_disabled;
// The bow is modelled straight. Its limbs are bent here into arcs, and the string, which is the part with green in its
// colour, runs from one tip to the other by way of the nock. combat/archery.gd works out the same arcs.
#include "res://world/shaders/light.gdshaderinc"
uniform sampler2D albedo : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform sampler2D relief : filter_linear_mipmap_anisotropic, repeat_disable;
uniform vec2 shade = vec2(1.);
uniform float curve = .7;
uniform vec3 nock = vec3(0., 0., .155);
const float STIFF = .07;
const float LIMB = .665;

void vertex() {
    float side = VERTEX.y < 0. ? -1. : 1.;
    float a = abs(VERTEX.y);
    if (COLOR.g > .5) {
        float whole = curve * LIMB;
        vec3 tip = vec3(0., (STIFF + sin(whole) / curve) * side, (1. - cos(whole)) / curve + .005);
        vec3 way = normalize(tip - nock) * side;
        vec3 x = normalize(cross(way, vec3(0., 0., 1.)));
        vec3 z = cross(x, way);
        VERTEX = mix(nock, tip, min(a / (STIFF + LIMB), 1.)) + x * VERTEX.x + z * VERTEX.z;
        NORMAL = normalize(x * NORMAL.x + way * NORMAL.y + z * NORMAL.z);
        TANGENT = normalize(x * TANGENT.x + way * TANGENT.y + z * TANGENT.z);
        BINORMAL = cross(NORMAL, TANGENT);
    } else if (a > STIFF) {
        float turned = curve * (a - STIFF);
        vec3 along = vec3(0., cos(turned), sin(turned) * side); // the way +y goes now
        vec3 z = vec3(0., -sin(turned) * side, cos(turned));
        VERTEX = vec3(VERTEX.x, (STIFF + sin(turned) / curve) * side, (1. - cos(turned)) / curve) + z * VERTEX.z;
        NORMAL = vec3(NORMAL.x, 0., 0.) + along * NORMAL.y + z * NORMAL.z;
        TANGENT = vec3(TANGENT.x, 0., 0.) + along * TANGENT.y + z * TANGENT.z;
        BINORMAL = vec3(BINORMAL.x, 0., 0.) + along * BINORMAL.y + z * BINORMAL.z;
    }
}

void fragment() {
    vec2 b = texture(relief, UV).rg * 2. - 1.;
    vec3 n = normalize(mat3(TANGENT, BINORMAL, NORMAL) * vec3(b, sqrt(max(.05, 1. - dot(b, b)))));
    n = mat3(INV_VIEW_MATRIX) * n;
    vec3 eye = mat3(INV_VIEW_MATRIX) * VIEW;
    vec3 c = texture(albedo, UV).rgb * .62 * lit(n, shade.x, shade.y * COLOR.r, 0.);
    c += sun_light * shade.x * .05 * pow(max(0., dot(n, normalize(eye + sun_way))), 20.);
    c += mix(side_light, sky_light, max(0., n.y)) * shade.y * COLOR.r * .07 * pow(1. - max(0., dot(n, eye)), 4.);
    ALBEDO = seen(c);
}
