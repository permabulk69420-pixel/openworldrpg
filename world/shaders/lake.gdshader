shader_type spatial;
render_mode unshaded, fog_disabled, blend_premul_alpha, depth_draw_never, cull_back;
// The lake: waves, and the wood on the shore across from you mirrored in them. UV is in metres and COLOR.r is how deep it is.
// It fills half of what one sees from its shore, so what only shows in the shallows is only worked out there.
#include "light.gdshaderinc"
#include "above.gdshaderinc"
uniform sampler2D ripple : filter_linear_mipmap, repeat_enable;
uniform sampler2D light : filter_linear, repeat_disable;
uniform sampler2D light2 : filter_linear, repeat_disable;
uniform vec4 region = vec4(-256., -256., 512., 512.); // corner and size
uniform vec4 basin = vec4(0., 0., 1., 1.); // its middle, and half as long and as wide
varying vec3 at;
varying flat vec3 eye;
varying float deep;
varying vec4 mist;

void vertex() {
    at = VERTEX;
    deep = COLOR.r * 2.5 - .5;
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
    float far = length(at - eye);
    vec3 look = (at - eye) / far;
    // Trains of small waves across each other, bigger where the wind falls on the water.
    float wind = smoothstep(.30, .72, texture(ripple, at.xz * .0065 + TIME * vec2(.0022, .0014)).x);
    vec2 w = (texture(ripple, at.xz * vec2(.19, .13) + TIME * vec2(.030, .021)).xy - .5) * 1.1;
    w += (texture(ripple, at.zx * vec2(.43, .36) + TIME * vec2(-.045, .038)).xy - .5) * .9;
    w += (texture(ripple, at.xz * .052 - TIME * vec2(.006, .010)).xy - .5) * .8;
    vec3 n = normalize(vec3(w.x, 4.2 / (.35 + wind) + far * .035, w.y));
    vec3 r = reflect(look, n);
    r.y = abs(r.y);
    vec2 there = (at.xz - region.xy) / region.zw;
    vec4 a_ = texture(light, there);
    vec4 b_ = texture(light2, there);
    vec2 s = vec2(sun_in(a_, b_), a_.a);
    float day = pow(s.g, .55);
    vec3 high = sky_in(r);
    // How high the wood stands where the mirrored look comes ashore.
    vec2 p = (at.xz - basin.xy) / basin.zw;
    vec2 q = r.xz / basin.zw;
    float qq = max(dot(q, q), 1e-7);
    float pq = dot(p, q);
    float t = (sqrt(max(pq * pq + qq * (1. - min(dot(p, p), .999)), 0.)) - pq) / qq;
    vec2 land = at.xz + r.xz * t;
    float side = smoothstep(basin.x - basin.z * .95, basin.x - basin.z * .35, land.x);
    float tall = mix(7., 20., side) * (.72 + .56 * texture(ripple, land * .023).x);
    float away = t * length(r.xz) + mix(26., 6., side);
    float rise = r.y / max(length(r.xz), .001) * away;
    float open = smoothstep(tall * .55, tall * 1.35, rise + w.x * 1.6);
    // Further off the waves are too small to see one by one, and all of them together hold some of the sky.
    open = mix(open, 1., smoothstep(8., 90., far) * (.32 + .46 * wind));
    // The trees round it are as dark as the sky over them is.
    vec3 mirror = mix(vec3(.083, .106, .056) * (sky_light * (.5 + .9 * s.g) + sun_light * .55 + side_light * .5), high, open);
    float f = 1. - clamp(dot(-look, n), 0., 1.);
    float fresnel = .035 + .965 * f * f * f * f * f;
    // How much water lies between the eye and the bed. Light bends, so it is never much more than the depth.
    float wet = max(deep, 0.);
    float murk = 1. - exp(-wet / max(.62, abs(look.y)) * 1.5);
    vec3 body = vec3(.020, .040, .034) * (sun_light * s.r * .55 + sky_light * day * .9);
    float edge = smoothstep(.0, .035, deep);
    float hide = murk * (1. - fresnel) + fresnel;
    vec3 c = body * murk * (1. - fresnel) + mirror * fresnel;
    // Wet stones are darker than dry ones, however thin the water.
    hide = max(hide, .30 * smoothstep(0., .05, deep));
    float glint = pow(max(0., dot(r, sun_way)), 260.);
    c += sun_light * s.r * glint * 2.6;
    if (torch.w > 0.) {
        c += by_torch(r, at) * (.03 + 1.6 * pow(max(0., dot(r, normalize(torch.xyz - at))), 160.));
    }
    if (deep < .9) {
        // The net of light that the sun throws on the bed.
        vec2 a = texture(ripple, UV * vec2(.34, .22) + TIME * vec2(.008, .011)).xy;
        vec2 b = texture(ripple, UV.yx * vec2(.47, .61) + vec2(0., TIME * .02)).xy;
        float net = max(1. - abs(a.y + b.x - 1.) * 5., 0.);
        c += sun_light * s.r * vec3(.035, .033, .021) * net * net * net * exp(-wet * 3.5) * smoothstep(.02, .10, deep);
        // It laps at the shore.
        float bubble = texture(ripple, UV * vec2(2.9, 2.1)).x;
        float lap = .035 + .022 * sin(TIME * .9 + texture(ripple, at.xz * .06).x * 9.);
        float froth = smoothstep(.020, .0, abs(deep - lap)) * smoothstep(.35, .65, bubble) * .5;
        c = mix(c, vec3(.50, .54, .54) * (sun_light * s.r * .5 + sky_light * day * .7), froth);
        hide = mix(hide, 1., froth);
        if (deep > .1) {
            vec2 leaf = pad(at.xz * 2.1 + vec2(3.1, 7.7), .85 * smoothstep(.10, .30, deep) * smoothstep(.72, .5, deep) * smoothstep(.42, .60, texture(ripple, at.xz * .045 + .37).y + .12));
            c = mix(c, vec3(.070, .108, .028) * leaf.y * (sun_light * s.r * .55 + sky_light * day * .75) + high * .035, leaf.x);
            hide = mix(hide, 1., leaf.x);
        }
    }
    c = mix(c, mist.rgb * hide, mist.a);
    ALBEDO = seen(c) * edge;
    ALPHA = clamp(hide, 0., 1.) * edge;
}
