shader_type spatial;
render_mode unshaded, fog_disabled, cull_disabled;
// What is in the pan. It lies still, or boils; bits of what was thrown in float about on it.
#include "res://world/shaders/light.gdshaderinc"
uniform vec3 colour = vec3(.2, .23, .22);
uniform float boils = 0.;
uniform float bits = 0.;
uniform vec3 shade = vec3(1., 1., 0.);
varying vec2 at;

vec2 luck(vec2 p) {
    return fract(sin(vec2(dot(p, vec2(127.1, 311.7)), dot(p, vec2(269.5, 183.3)))) * 43758.5453);
}

// Bubbles that swell and burst, one to a cell: how high it stands here, and which way it slopes.
vec3 bubble(vec2 p, float t) {
    vec2 cell = floor(p);
    vec3 sum = vec3(0.);
    for (int i = -1; i <= 1; i++) {
        for (int j = -1; j <= 1; j++) {
            vec2 c = cell + vec2(float(i), float(j));
            vec2 k = luck(c);
            float life = t * (.7 + k.x) + k.y * 7.;
            vec2 where = c + .2 + .6 * luck(c + floor(life) * 3.1);
            float size = .48 * sqrt(fract(life)) * (.4 + .6 * k.x);
            vec2 to = p - where;
            float r = length(to) / max(size, .01);
            float dome = sqrt(max(0., 1. - r * r));
            sum += vec3(dome, to / max(size, .01) * step(r, 1.));
        }
    }
    return sum;
}

void vertex() {
    at = VERTEX.xz;
}

void fragment() {
    float r = length(at);
    if (r > 1.) {
        discard;
    }
    vec3 b = bubble(at * 4.2, TIME * 1.5) * boils + bubble(at * 8.5 + 3.7, TIME * 2.1) * boils * .5;
    vec2 wave = .05 * vec2(sin(at.y * 9. + TIME * 2.1), sin(at.x * 8. - TIME * 1.7)) * (.3 + boils);
    vec3 n = normalize(vec3(b.y * .9 + wave.x, 1., b.z * .9 + wave.y));
    vec3 eye = mat3(INV_VIEW_MATRIX) * VIEW;
    vec3 c = colour * (.80 + .35 * min(b.x, 1.));
    // Petals and leaves going round.
    float turn = TIME * .12 * (1. + boils);
    vec2 q = mat2(vec2(cos(turn), sin(turn)), vec2(-sin(turn), cos(turn))) * at * 5.;
    vec2 cell = floor(q);
    vec2 k = luck(cell);
    float speck = smoothstep(.30, .22, length((fract(q) - .3 - .4 * k) * vec2(1., 1. + k.x * 1.5))) * step(k.y, bits);
    c = mix(c, colour * mix(vec3(1.7, 1.5, 1.2), vec3(.45), step(.5, k.x)) + .03, speck * .8);
    c *= mix(.55, 1., smoothstep(1., .82, r));
    vec3 l = lit(n, shade.x, shade.y, .3);
    c *= l * .8;
    // The room in its surface.
    float edge = pow(1. - max(0., dot(n, eye)), 4.);
    c += mix(side_light, sky_light, .4) * shade.y * (.03 + .30 * edge);
    c += sun_light * shade.x * .5 * pow(max(0., dot(n, normalize(eye + sun_way))), 60.);
    ALBEDO = seen(c);
}
