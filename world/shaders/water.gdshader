shader_type spatial;
render_mode unshaded, fog_disabled, blend_mix, depth_draw_never, cull_back;
// The stream and the pond. UV runs across it and down it in metres, COLOR.r is how deep it is and COLOR.g how still.
#include "light.gdshaderinc"
uniform sampler2D ripple : filter_linear_mipmap, repeat_enable;
uniform sampler2D light : filter_linear, repeat_disable;
uniform sampler2D sky : source_color, filter_linear, repeat_enable;
uniform vec4 region = vec4(-256., -256., 512., 512.); // corner and size
varying vec3 at;
varying flat vec3 eye;
varying float deep;
varying flat float moves;
varying vec4 mist;

void vertex() {
    at = VERTEX;
    deep = COLOR.r * 2.;
    moves = 1. - .93 * COLOR.g;
    eye = MAIN_CAM_INV_VIEW_MATRIX[3].xyz;
    mist = air(at, eye);
}

void fragment() {
    vec2 a = texture(ripple, UV * vec2(.34, .22) + vec2(0., -TIME * .21 * moves)).xy;
    vec2 b = texture(ripple, UV.yx * vec2(.47, .61) + vec2(-TIME * .33 * moves, TIME * .02)).xy;
    vec2 bump = (a + b - 1.) * (.35 + .65 * moves);
    float far = length(at - eye);
    vec3 n = normalize(vec3(bump.x, 1.6 + far * .12, bump.y));
    vec3 look = (at - eye) / far;
    vec3 r = reflect(look, n);
    r.y = abs(r.y);
    vec2 s = texture(light, (at.xz - region.xy) / region.zw).rg;
    // Overhead there is sky between the crowns, and lower down it is all trees.
    float open = smoothstep(-.05, .42, r.y + (s.g - .3) * .4);
    vec3 above = texture(sky, vec2(atan(r.x, -r.z) / TAU + .5, 1. - (asin(clamp(r.y, 0., 1.)) / PI + .03) / .53)).rgb;
    vec3 mirror = mix(vec3(.17, .23, .16) * (.5 + .9 * s.g), above, open);
    float glint = pow(max(0., dot(r, sun_way)), 260.) * s.r;
    float fresnel = .06 + .94 * pow(1. - clamp(dot(-look, n), 0., 1.), 5.);
    // Clear, brown-green where it is deep, with the bed showing through.
    float murk = clamp(deep * .9, 0., .34);
    vec3 body = vec3(.10, .115, .06) * lit(vec3(0., 1., 0.), s.r, s.g, 0.);
    // White where it breaks along the stones.
    float foam = smoothstep(.60, .84, a.x * .6 + b.y * .5 + .30 * smoothstep(.14, .03, deep)) * smoothstep(.0, .05, deep) * .4 * smoothstep(.2, .8, moves);
    float solid = fresnel + murk * (1. - fresnel);
    vec3 c = (mirror * fresnel + body * murk * (1. - fresnel)) / solid;
    c += sun_light * glint * 3.;
    c = mix(c, vec3(.62) * lit(vec3(0., 1., 0.), s.r, s.g, 0.), foam);
    ALBEDO = seen(mix(c, mist.rgb, mist.a));
    ALPHA = clamp(solid + foam + glint, 0., 1.) * smoothstep(0., .035, deep);
}
