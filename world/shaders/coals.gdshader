shader_type spatial;
render_mode unshaded, fog_disabled;
// Live coals: white hot in the cracks and underneath, red on the sides, grey ash on top. The glow creeps about.
#include "light.gdshaderinc"
uniform float heat = 1.;
varying vec3 at;
varying vec3 up;

float bits(vec3 p) {
    return fract(sin(dot(floor(p), vec3(12.99, 78.23, 37.72))) * 43758.55);
}
float drift(vec3 p) {
    vec3 f = fract(p);
    f = f * f * (3. - 2. * f);
    return mix(mix(mix(bits(p), bits(p + vec3(1, 0, 0)), f.x), mix(bits(p + vec3(0, 1, 0)), bits(p + vec3(1, 1, 0)), f.x), f.y),
        mix(mix(bits(p + vec3(0, 0, 1)), bits(p + vec3(1, 0, 1)), f.x), mix(bits(p + vec3(0, 1, 1)), bits(p + vec3(1, 1, 1)), f.x), f.y), f.z);
}

void vertex() {
    at = VERTEX;
    up = mat3(MODEL_MATRIX) * NORMAL;
}

void fragment() {
    vec3 n = normalize(up);
    float slow = drift(at * 9. + vec3(0., TIME * .22, TIME * .13));
    float fine = drift(at * 130.);
    // Hot in the middle and low down; ash keeps the tops cool.
    float hot = COLOR.r * 1.15 + (slow - .5) * .75 + (COLOR.g - .5) * .5 - COLOR.b * .22 - max(n.y, 0.) * .38 - fine * .22;
    hot = clamp(hot * mix(.55, 1.15, min(heat, 1.)) + .22 * heat + .30 * max(heat - 1., 0.), 0., 1.35);
    vec3 cold = mix(vec3(.012, .010, .009), vec3(.17, .155, .14), smoothstep(.45, .9, n.y * .8 + fine * .5));
    vec3 glow = mix(vec3(.55, .035, .003), vec3(2.6, .55, .05), smoothstep(.30, .70, hot));
    glow = mix(glow, vec3(4.2, 2.1, .55), smoothstep(.72, 1.15, hot));
    vec3 c = mix(cold * (.5 + 2. * hot), glow, smoothstep(.16, .42, hot));
    ALBEDO = seen(c);
}
