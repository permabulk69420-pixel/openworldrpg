// The sky: two photographs, and how far it is from one to the other. They are turned so that their sun is under the real one,
// and stretched so that it is as high.
global uniform sampler2D sky_a : source_color, filter_linear, repeat_enable;
global uniform sampler2D sky_b : source_color, filter_linear, repeat_enable;
global uniform vec4 fit_a; // turn, how high the sun is and how high it is in the picture (1 is overhead), brightness
global uniform vec4 fit_b;
global uniform float sky_k;

// The angles are the dear part, and both pictures share them.
vec2 angles(vec3 way) {
    return vec2(atan(way.x, -way.z) * .159155, asin(clamp(way.y, -1., 1.)) * .63662);
}
vec2 above_uv(vec2 way, vec4 fit) {
    float up = way.y;
    up = up < fit.y ? up * (up > 0. ? fit.z / fit.y : 1.) : fit.z + (up - fit.y) * (1. - fit.z) / (1. - fit.y);
    // The picture runs from 5.4 degrees under the horizon to straight up.
    return vec2(way.x + fit.x, clamp(1. - (up * .5 + .03) / .53, .001, .999));
}
#define sky_at_(a) (sky_k <= 0. ? textureLod(sky_a, above_uv(a, fit_a), 0.).rgb * fit_a.w : mix(textureLod(sky_a, above_uv(a, fit_a), 0.).rgb * fit_a.w, textureLod(sky_b, above_uv(a, fit_b), 0.).rgb * fit_b.w, sky_k))
#define sky_in(way) sky_at_(angles(way))
