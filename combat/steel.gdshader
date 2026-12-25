shader_type spatial;
render_mode unshaded, fog_disabled;
// Astra's sword and shield. The second UV says what is metal, and how much light reaches it.
#include "res://world/shaders/light.gdshaderinc"

uniform sampler2D albedo : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform sampler2D relief : filter_linear_mipmap_anisotropic, repeat_disable;
uniform vec3 shade = vec3(1., 1., 0.); // sun, sky and lamps

void fragment() {
    vec3 base = texture(albedo, UV).rgb;
    vec3 detail = texture(relief, UV).rgb;
    float rough = detail.b;
    float metal = UV2.x;
    float ao = UV2.y;
    vec2 bump = detail.rg * 2. - 1.;
    vec3 tangent_normal = vec3(bump, sqrt(max(.05, 1. - dot(bump, bump))));
    vec3 n = mat3(INV_VIEW_MATRIX) * normalize(mat3(TANGENT, BINORMAL, NORMAL) * tangent_normal);
    vec3 eye = mat3(INV_VIEW_MATRIX) * VIEW;
    vec3 light = lit(n, shade.x, shade.y, 0.) + by_lamps(n, shade.z) + by_torch(n, HERE);

    // Approximate the broad reflections of the sky, hills and earth from the time-of-day lights.
    // No additional render targets or scene reads on the headset.
    vec3 ray = reflect(-eye, n);
    float blur = .032 + rough * rough * .64;
    float sky = smoothstep(.09 - blur, .09 + blur, ray.y);
    vec3 below = mix(ground_light, .20 * side_light, smoothstep(-.62, .035, ray.y));
    vec3 above = mix(1.75 * side_light, .82 * sky_light, smoothstep(.11, .84, ray.y));
    vec3 reflected = mix(below, above, sky) * shade.y;
    float grazing = pow(1. - clamp(dot(n, eye), 0., 1.), 4.);
    float spot = pow(max(0., dot(ray, sun_way)), mix(130., 4., rough));
    vec3 glint = sun_light * shade.x * spot * (1. - rough);

    vec3 c = base * (.51 + .49 * base) * light * .71;
    c += .075 * glint + .045 * shade.y * sky_light * grazing;
    vec3 alloy = base * (light * .255 + reflected * (1.22 - .64 * rough) + glint * 1.4);
    alloy += grazing * reflected * .27;
    ALBEDO = held(mix(c, alloy, metal) * ao);
}
