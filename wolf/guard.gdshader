shader_type spatial;
render_mode unshaded, fog_disabled, cull_disabled, alpha_to_coverage;
#include "res://world/shaders/light.gdshaderinc"

uniform sampler2D fibers : source_color, filter_linear_mipmap, repeat_disable;
uniform vec3 shade = vec3(.72, 1., 0.);
varying vec4 mist;
varying vec3 glow;

void vertex() {
    vec3 at = (MODEL_MATRIX * vec4(VERTEX, 1.)).xyz;
    vec3 n = normalize(mat3(MODEL_MATRIX) * NORMAL);
    vec3 eye = MAIN_CAM_INV_VIEW_MATRIX[3].xyz;
    mist = air(at, eye);
    float sky = shade.y * mix(.57, 1., smoothstep(-.85, .3, n.y));
    vec3 light = lit(n, shade.x, sky, .12) + by_lamps(n, shade.z) + by_torch(n, at);
    float edge = pow(1. - abs(dot(n, normalize(eye-at))), 3.);
    glow = (.69 * light + .32 * edge * sky * sky_light) * pow(COLOR.rgb, vec3(.65));
}

void fragment() {
    vec4 sample_ = texture(fibers, UV);
    ALPHA = sample_.a;
    ALPHA_SCISSOR_THRESHOLD = .34;
    ALPHA_ANTIALIASING_EDGE = .16;
    ALPHA_TEXTURE_COORDINATE = UV * vec2(textureSize(fibers,0));
    ALBEDO = seen(mix(glow * sample_.rgb * 1.245, mist.rgb, mist.a));
}
