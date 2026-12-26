shader_type spatial;
render_mode unshaded, fog_disabled, cull_disabled;
// As thing.gdshader, for food somebody has begun: pieces are gone out of it, and one sees what it is made of.
#include "res://world/shaders/light.gdshaderinc"
uniform sampler2D albedo : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform vec3 shade = vec3(1., 1., 0.);
uniform float shine = .1;
uniform vec3 tint = vec3(1.);
uniform vec3 inside = vec3(.8, .7, .5);
uniform vec4 bites[6]; // where, in the thing's own frame, and how wide
uniform int many = 0;
varying vec3 own;
varying vec3 seen_from;

void vertex() {
    own = VERTEX;
    seen_from = (inverse(MODELVIEW_MATRIX) * vec4(0., 0., 0., 1.)).xyz;
}

void fragment() {
    // Teeth leave an edge that is not quite round.
    vec3 rough = .0011 * sin(own.yzx * 410. + sin(own.zxy * 230.) * 2.) + .0005 * sin(own.zxy * 1100.);
    for (int i = 0; i < many; i++)
        if (distance(own + rough, bites[i].xyz) < bites[i].w) discard;
    vec3 c;
    vec3 n;
    float wet;
    if (FRONT_FACING) {
        n = normalize(mat3(INV_VIEW_MATRIX) * NORMAL);
        c = texture(albedo, UV).rgb * tint;
        wet = shine;
    } else {
        // One looks into the hole: the far side of whichever bite is deepest there.
        vec3 way = normalize(own - seen_from);
        float far = distance(own, seen_from);
        float deep = 0.;
        vec3 m = -way;
        vec3 at = own;
        for (int i = 0; i < many; i++) {
            vec3 o = seen_from - bites[i].xyz;
            float b = dot(o, way);
            float d = b * b - dot(o, o) + bites[i].w * bites[i].w;
            float t = d > 0. ? sqrt(d) - b : 0.;
            if (t > deep && t < far + .004) {
                deep = t;
                at = seen_from + way * t;
                m = (bites[i].xyz - at) / bites[i].w;
            }
        }
        n = normalize(mat3(MODEL_MATRIX) * m);
        c = inside * (.86 + .14 * sin(at.x * 1500. + sin(at.y * 1130.) * 2.) * sin(at.z * 1370. + sin(at.x * 990.) * 2.));
        wet = .12;
    }
    vec3 eye = mat3(INV_VIEW_MATRIX) * VIEW;
    c *= .62 * (lit(n, shade.x, shade.y, .06) + by_lamps(n, shade.z) + by_torch(n, HERE));
    c += sun_light * shade.x * wet * .55 * pow(max(0., dot(n, normalize(eye + sun_way))), mix(14., 90., wet));
    c += mix(side_light, sky_light, max(0., n.y)) * shade.y * (.02 + .30 * wet) * pow(1. - max(0., dot(n, eye)), 4.);
    ALBEDO = held(c);
}
