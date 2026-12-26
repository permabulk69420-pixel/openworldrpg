shader_type spatial;
render_mode unshaded, fog_disabled, cull_disabled;
// Those who stand round the circle. There is a pale light over it and there are torches behind them, so that they are mostly
// shapes with a bright edge. Everything is worked out at the corners: there are many of them and they stand in the dark.
#include "res://world/shaders/light.gdshaderinc"
uniform float wild = .4; // how much they are beside themselves
uniform float clock = 0.;
uniform vec3 lamp = vec3(0., 2.4, 0.); // over the circle, in the world
varying vec3 light;

void vertex() {
    vec4 me = INSTANCE_CUSTOM; // when, how fast, what colour, how far back
    float t = clock * me.y + me.x * 6.283;
    float s = .5 + .5 * sin(t);
    s = s * s * (3. - 2. * s);
    float much = mix(.55, 1.15, wild);
    VERTEX += CUSTOM0.xyz * s * much;
    // They jump up and down when it gets good.
    VERTEX.y += abs(sin(t * .5 + me.x * 3.)) * .075 * smoothstep(.55, 1., wild) * (.4 + me.z);
    VERTEX.x += sin(t * .37 + me.x * 9.) * .025 * smoothstep(.2, 1.4, VERTEX.y);
    vec3 p = (MODEL_MATRIX * vec4(VERTEX, 1.)).xyz;
    vec3 n = normalize(mat3(MODEL_MATRIX) * NORMAL);
    vec3 eye = normalize(MAIN_CAM_INV_VIEW_MATRIX[3].xyz - p);
    vec3 to = lamp - p;
    float far = dot(to, to);
    vec3 c = COLOR.rgb * mix(vec3(1.), (.50 + .9 * fract(me.z * 7.1)) * (vec3(.80) + .40 * fract(vec3(me.z * 5.3, me.z * 3.7, me.z * 11.9))), COLOR.a);
    vec3 falls = vec3(1.02, .84, .60) * max(0., dot(n, normalize(to)) * .85 + .15) * 3.1 / (1.6 + far);
    // From behind, off the wall and the torches on it.
    vec3 out_ = normalize(vec3(p.x - lamp.x, .9, p.z - lamp.z));
    float edge = pow(1. - abs(dot(n, eye)), 2.2);
    float torches = fire_now * (.85 + .15 * sin(clock * 9. + me.x * 40.));
    falls += vec3(1.5, .60, .19) * max(0., dot(n, out_) * .5 + .28) * .55 * torches;
    edge *= min(1., dot(COLOR.rgb, vec3(2.8)));
    light = c * falls + vec3(1.30, .56, .19) * edge * max(0., dot(n, out_) + .55) * .17 * torches;
}

void fragment() {
    ALBEDO = FRONT_FACING ? seen(light) : vec3(.002); // one looks into the backs of their heads through the eyes
}
