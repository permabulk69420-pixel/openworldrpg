shader_type spatial;
render_mode unshaded, fog_disabled;
#define FLAT
// Bark, rock and dead wood.
#include "light.gdshaderinc"
#include "thing.gdshaderinc"
uniform sampler2D albedo : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D relief : filter_linear_mipmap, repeat_enable;
uniform float loose = 0.; // 1 for a single thing with no instance data
varying vec3 up;
varying vec3 along;
varying vec3 across;
varying vec3 shade; // sun, sky, tone
varying float glow;
varying vec4 mist;

void vertex() {
    float next = ready(MODEL_MATRIX, MAIN_CAM_INV_VIEW_MATRIX[3].xyz);
    if (swap.z < .5) {
        VERTEX += CUSTOM0.xyz * next;
    } else if (swap.z > 1.5) {
        VERTEX *= 1. - next;
    }
    vec3 at = (MODEL_MATRIX * vec4(VERTEX, 1.)).xyz;
    shade = vec3(sun_at(suns_of(INSTANCE_CUSTOM), VERTEX) * min(1., COLOR.r * 2.5), COLOR.r, .84 + .32 * fract(COLOR.b * 7.31));
    if (tall > 0.) {
        shade.y = mix(shade.y, COLOR.r, clamp(VERTEX.y / tall, 0., 1.));
    }
    shade.xy = mix(shade.xy, vec2(.75, .8), loose);
    glow = sun_at(lamps_of(INSTANCE_CUSTOM), VERTEX) * (1. - loose);
    mat3 turn = mat3(MODEL_MATRIX);
    up = turn * NORMAL;
    along = turn * TANGENT;
    across = turn * BINORMAL;
    mist = air(at, MAIN_CAM_INV_VIEW_MATRIX[3].xyz);
}

void fragment() {
    vec3 c = texture(albedo, UV).rgb * shade.z;
#ifdef FLAT
    vec3 n = normalize(up);
#else
    vec2 b = texture(relief, UV).xy * 2. - 1.;
    vec3 n = normalize(normalize(along) * b.x + normalize(across) * b.y + normalize(up) * sqrt(max(.05, 1. - dot(b, b))));
#endif
    vec3 l = lit(n, shade.x, shade.y, 0.) + by_lamps(n, glow);
    if (torch.w > 0.) l += by_torch(n, HERE);
    c *= l;
    ALBEDO = seen(mix(c, mist.rgb, mist.a));
}
