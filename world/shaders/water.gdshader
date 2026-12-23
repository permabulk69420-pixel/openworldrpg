shader_type spatial;
render_mode unshaded, fog_disabled, blend_mix, depth_draw_never, cull_back;
// The stream. UV runs across it and down it in metres, COLOR.r is how deep it is.
#include "light.gdshaderinc"
uniform sampler2D ripple : filter_linear_mipmap, repeat_enable;
uniform sampler2D light : filter_linear, repeat_disable;
uniform sampler2D sky : source_color, filter_linear, repeat_enable;
uniform float across = 512.;
varying vec3 at;
varying flat vec3 eye;
varying float deep;
varying vec4 mist;

void vertex() {
    at = VERTEX;
    deep = COLOR.r * 2.;
    eye = MAIN_CAM_INV_VIEW_MATRIX[3].xyz;
    mist = air(at, eye);
}

void fragment() {
    vec2 a = texture(ripple, UV * vec2(.34, .22) + vec2(0., -TIME * .21)).xy;
    vec2 b = texture(ripple, UV.yx * vec2(.47, .61) + vec2(-TIME * .33, TIME * .02)).xy;
    vec2 bump = (a + b - 1.);
    vec3 n = normalize(vec3(bump.x * .55, 1., bump.y * .55));
    vec3 look = normalize(at - eye);
    vec3 r = reflect(look, n);
    r.y = abs(r.y);
    vec2 s = texture(light, at.xz / across + .5).rg;
    // Overhead there is sky between the crowns, and lower down it is all trees.
    float open = smoothstep(.05, .60, r.y + (s.g - .25) * .7);
    vec3 above = texture(sky, vec2(atan(r.x, -r.z) / TAU + .5, 1. - (asin(clamp(r.y, 0., 1.)) / PI + .03) / .53)).rgb;
    vec3 mirror = mix(vec3(.05, .066, .04) * (.5 + s.g), above, open);
    float glint = pow(max(0., dot(r, sun_way)), 220.) * s.r;
    float fresnel = .05 + .95 * pow(1. - clamp(dot(-look, n), 0., 1.), 5.);
    vec3 body = vec3(.045, .058, .034) * lit(vec3(0., 1., 0.), s.r, s.g, 0.);
    // Foam where it breaks along the stones.
    float foam = smoothstep(.62, .86, a.x * .6 + b.y * .5 + .30 * smoothstep(.14, .03, deep)) * smoothstep(.0, .05, deep) * .35;
    float murk = clamp(deep * 1.3, 0., .5);
    float solid = clamp(fresnel + murk, 0., 1.);
    vec3 c = mix(body * murk / max(solid, .01), mirror, clamp(fresnel / max(solid, .01), 0., 1.));
    c += sun_light * glint * 3.;
    c = mix(c, vec3(.62) * lit(vec3(0., 1., 0.), s.r, s.g, 0.), foam);
    ALBEDO = seen(mix(c, mist.rgb, mist.a));
    ALPHA = clamp(solid + foam + glint, 0., 1.) * smoothstep(0., .035, deep);
}
