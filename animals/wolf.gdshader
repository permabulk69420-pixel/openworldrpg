shader_type spatial;
render_mode unshaded, fog_disabled;
// The wolf's skin with its short hair, lit like everything else by what reaches the place where he stands.
#include "res://world/shaders/light.gdshaderinc"
uniform sampler2D albedo : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform vec3 shade = vec3(1., 1., 0.); // sun, sky and lamps
varying vec4 mist;

void vertex() {
    mist = air((MODEL_MATRIX * vec4(VERTEX, 1.)).xyz, MAIN_CAM_INV_VIEW_MATRIX[3].xyz);
}

void fragment() {
    vec3 n = mat3(INV_VIEW_MATRIX) * normalize(NORMAL);
    vec3 eye = mat3(INV_VIEW_MATRIX) * VIEW;
    vec3 coat = texture(albedo, UV).rgb;
    float own = COLOR.r; // what his own body leaves
    float under = mix(.55, 1., smoothstep(-.9, .3, n.y)) * mix(.30, 1., own);
    vec3 l = lit(n, shade.x * smoothstep(.12, .7, own), shade.y * under, .08) + by_lamps(n, shade.z);
    if (torch.w > 0.) l += by_torch(n, HERE);
    vec3 c = coat * .60 * l;
    float rim = 1. - max(0., dot(n, eye));
    c += mix(side_light, sky_light, max(0., n.y)) * shade.y * under * coat * .40 * rim * rim * rim;
    // His eyes and his nose are wet.
    if (UV.y > .923 && (UV.x < .1245 || (UV.x > .2505 && UV.x < .3745))) {
        float wet = UV.x < .1245 ? 1. : .22;
        c += sun_light * shade.x * wet * pow(max(0., dot(n, normalize(eye + sun_way))), mix(24., 220., wet)) * 1.4;
        c += sky_light * shade.y * wet * (.035 + .30 * smoothstep(.55, .95, reflect(-eye, n).y));
    }
    ALBEDO = seen(mix(c, mist.rgb, mist.a));
}
