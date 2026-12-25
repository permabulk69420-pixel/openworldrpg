shader_type spatial;
render_mode unshaded, fog_disabled, blend_premul_alpha, depth_draw_never, cull_back;
// The stream and the pond. UV runs across it and down it in metres, COLOR.r is how deep it is and COLOR.g how still. The
// lake has a shader of its own.
// What it hides of its bed goes by how much water the eye looks through. Light that plays on the bed is only added.
#include "light.gdshaderinc"
#include "above.gdshaderinc"
uniform sampler2D ripple : filter_linear_mipmap, repeat_enable;
uniform sampler2D light : filter_linear, repeat_disable;
uniform sampler2D light2 : filter_linear, repeat_disable;
uniform vec4 region = vec4(-256., -256., 512., 512.); // corner and size
varying vec3 at;
varying flat vec3 eye;
varying float deep;
varying flat float still;
varying vec4 mist;

void vertex() {
    at = VERTEX;
    deep = COLOR.r * 2.5 - .5;
    still = COLOR.g;
    eye = MAIN_CAM_INV_VIEW_MATRIX[3].xyz;
    mist = air(at, eye);
}

// One lily pad in every cell or none: how much of it is here, and how light it is.
vec2 pad(vec2 p, float much) {
    vec2 c = floor(p);
    vec3 r = fract(sin(vec3(dot(c, vec2(127.1, 311.7)), dot(c, vec2(269.5, 183.3)), dot(c, vec2(419.2, 371.9)))) * 43758.5453);
    vec2 d = fract(p) - .5 - (r.xy - .5) * .42;
    float a = atan(d.y, d.x) + r.z * 6.283;
    float big = .16 + .14 * r.z;
    float far = length(d) / big;
    float notch = smoothstep(.06, .10, abs(sin(a * .5)) * far + step(0., -cos(a)) );
    float on = smoothstep(1., .94, far) * notch * step(r.x, much);
    return vec2(on, .75 + .35 * r.y - .18 * smoothstep(.75, 1., far) + .10 * cos(a * 9.) * far);
}

void fragment() {
    float moves = 1. - still;
    float far = length(at - eye);
    vec2 a = texture(ripple, UV * vec2(.34, .22) + vec2(0., -TIME * .21 * moves) + still * TIME * vec2(.008, .011)).xy;
    vec2 b = texture(ripple, UV.yx * vec2(.47, .61) + vec2(-TIME * .33 * moves, TIME * .02)).xy;
    // Wind comes over the pond in patches.
    float gust = mix(1., .22 + .5 * texture(ripple, at.xz * .021 + TIME * .012).x, still);
    vec2 bump = (a + b - 1.) * gust;
    if (still > .5) bump += (texture(ripple, at.xz * 1.13 + TIME * vec2(.05, .03)).xy + texture(ripple, at.zx * .83 - TIME * vec2(.02, .06)).xy - 1.) * gust * .8 * exp(-far * .05);
    vec3 n = normalize(vec3(bump.x, 1.5 + far * .10, bump.y));
    vec3 look = (at - eye) / far;
    vec3 r = reflect(look, n);
    r.y = abs(r.y);
    vec2 there = (at.xz - region.xy) / region.zw;
    vec4 a_ = texture(light, there);
    vec4 b_ = texture(light2, there);
    vec2 s = vec2(sun_in(a_, b_), a_.a);
    float day = pow(s.g, .55);
    // Overhead there is sky between the crowns, and lower down it is all trees.
    float open = mix(smoothstep(-.05, .42, r.y + (s.g - .3) * .4), smoothstep(.04, .19, r.y + (a.x - .5) * .08), still);
    vec3 high = sky_in(r);
    // The trees round it are as dark as the sky over them is.
    vec3 mirror = mix(vec3(.083, .106, .056) * sky_light * (.5 + .9 * s.g), high, open);
    float fresnel = .035 + .965 * pow(1. - clamp(dot(-look, n), 0., 1.), 5.);
    // How much water lies between the eye and the bed. Light bends, so it is never much more than the depth.
    float wet = max(deep, 0.);
    float through = wet / max(.62, abs(look.y));
    float murk = 1. - exp(-through * mix(1.9, 4.2, still));
    vec3 body = mix(vec3(.052, .062, .030), vec3(.046, .058, .020), still) * (sun_light * s.r * .55 + sky_light * day * .9);
    float edge = smoothstep(.0, .035, deep);
    float hide = murk * (1. - fresnel) + fresnel;
    vec3 c = body * murk * (1. - fresnel) + mirror * fresnel;
    // Wet stones are darker than dry ones, however thin the water.
    hide = max(hide, .30 * smoothstep(0., .05, deep));
    // The sun on the ripples, and the net of light it throws on the bed.
    float glint = pow(max(0., dot(r, sun_way)), 520.);
    c += sun_light * s.r * glint * 2.6;
    c += by_torch(r, at) * (.03 + 1.6 * pow(max(0., dot(r, normalize(torch.xyz - at))), 160.));
    float net = 1. - abs(a.y + b.x - 1.) * 5.;
    c += sun_light * s.r * vec3(.10, .095, .06) * pow(max(net, 0.), 3.) * exp(-wet * 3.5) * smoothstep(.02, .10, deep) * mix(1., .35, still);
    // White where it breaks over stones near the bank, torn into bubbles.
    float shallow = smoothstep(.26, .05, deep);
    float bubble = texture(ripple, UV * vec2(2.9, 2.1) + vec2(0., -TIME * .55 * moves)).x;
    float froth = smoothstep(.70 - .16 * shallow, .92, a.x * .55 + b.y * .55) * smoothstep(.34, .66, bubble) * mix(.10, .62, shallow) * smoothstep(.2, .8, moves) * smoothstep(.0, .03, deep);
    vec3 white = vec3(.50, .54, .54) * (sun_light * s.r * .5 + sky_light * day * .7);
    c = mix(c, white, froth);
    hide = mix(hide, 1., froth);
    if (still > .5) {
        vec2 p = pad(at.xz * 2.1 + vec2(3.1, 7.7), .85 * smoothstep(.10, .30, deep) * smoothstep(.72, .5, deep) * smoothstep(.42, .60, texture(ripple, at.xz * .045 + .37).y + .12));
        vec3 leaf = vec3(.070, .108, .028) * p.y * (sun_light * s.r * .55 + sky_light * day * .75) + high * .035;
        c = mix(c, leaf, p.x);
        hide = mix(hide, 1., p.x);
    }
    c = mix(c, mist.rgb * hide, mist.a);
    ALBEDO = seen(c) * edge;
    ALPHA = clamp(hide, 0., 1.) * edge;
}
