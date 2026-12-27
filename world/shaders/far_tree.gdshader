shader_type spatial;
render_mode unshaded, fog_disabled, cull_disabled, world_vertex_coords;
// A tree so far off that a picture will do. The atlas has eight views of each kind, one kind a row, `rows` of them.
// COLOR.r says which row and COLOR.g how tall. They stand by the thousand behind each other, so what a pixel costs is kept
// to one look at the picture: the light is worked out at the corners, which follow the outline of the tree.
#include "light.gdshaderinc"
#include "wood.gdshaderinc"
uniform sampler2D albedo : source_color, filter_linear_mipmap, repeat_disable;
uniform float rows = 4.;
uniform vec2 outline[20]; // five heights for each kind, and how far it reaches there to either side
uniform vec3 mean = vec3(.05, .07, .03); // what colour the picture is on the whole
uniform vec2 comes = vec2(0.); // from where to where the picture takes the place of the model (world/growth.gd)
uniform float bright = 1.;
varying float cut;
varying vec3 much;
varying vec3 more;

void vertex() {
    float row = floor(COLOR.r * 8.);
    float tall = COLOR.g * 32.;
    vec3 at = MODEL_MATRIX[3].xyz;
    vec3 eye = MAIN_CAM_INV_VIEW_MATRIX[3].xyz;
    cut = .32;
    if (comes.y > 0.) {
        float luck = 1. + .24 * (.5 - fract(at.x * .37 + at.z * .73));
        cut = mix(1.01, .32, smoothstep(comes.x * luck, mix(comes.x, comes.y, .6) * luck, distance(at.xz, eye.xz)));
    }
    // Deep in the wood, and far off, most of them are hidden by the rest. Fewer do.
    float deep = valley.z > 0. ? 1. : smoothstep(.62, .40, COLOR.a);
    float keep = 1. - .72 * deep * smoothstep(240., 620., distance(at, eye));
    float size = length(MODEL_MATRIX[1].xyz) * clamp((keep - fract(COLOR.b * 13.7)) * 12., 0., 1.);
    vec2 card = outline[int(row) * 5 + int(UV.y * 4. + .5)];
    float hand = UV.x * 2. - 1.;
    card.x = max(card.x, (rise(at.xz) - 2.) / max(size * tall, 1.)); // the rest is under the crowns
    vec3 to = normalize(vec3(eye.x - at.x, 0., eye.z - at.z));
    vec2 z = normalize(MODEL_MATRIX[2].xz);
    // The way to the eye as the tree itself sees it.
    vec2 own = vec2(to.x * z.y - to.z * z.x, to.x * z.x + to.z * z.y);
    float view = round(atan(own.x, own.y) / TAU * 8.);
    vec3 side = vec3(to.z, 0., -to.x);
    vec3 p = at + (side * (card.y * hand) + vec3(0., card.x, 0.)) * size * tall;
    UV = vec2((mod(view + 16., 8.) + clamp(.5 + card.y * hand * 2., .01, .99)) / 8., (row + clamp(1. - card.x, .004, .996)) / rows);
    // It is round: its left side looks to the left.
    vec3 n = normalize(side * hand * .85 + to * .55 + vec3(0., .20 + .5 * card.x, 0.));
    vec4 sun = suns_of(INSTANCE_CUSTOM);
    float h = clamp(card.x, .06, .92);
    float s = h < .34 ? mix(sun.x, sun.y, (h - .06) / .28) : (h < .62 ? mix(sun.y, sun.z, (h - .34) / .28) : mix(sun.z, sun.w, (h - .62) / .30));
    s *= .78; // its own branches shade each other
    vec3 c = mean * bright * lit(n, s, mix(COLOR.a, 1., h), .4) * (.82 + .36 * fract(COLOR.b * 7.31));
    vec4 mist = air(p, eye);
    more = seen(mist.rgb * mist.a);
    much = (seen(mix(c, mist.rgb, mist.a)) - more) / mean;
    VERTEX = p;
}

void fragment() {
    vec4 t = texture(albedo, UV);
    ALPHA = t.a;
    ALPHA_SCISSOR_THRESHOLD = cut;
    ALBEDO = t.rgb * much + more;
}
