shader_type spatial;
render_mode unshaded, fog_disabled, blend_premul_alpha, depth_draw_never, cull_back, shadows_disabled;
// Gold leaf never lies quite flat, so as the head moves other bits of it catch the lamp. It only adds light: the headset
// draws the page itself behind this.
uniform sampler2D gold : filter_linear, repeat_disable;
uniform mat3 book_turn = mat3(1.);
uniform float much = 1.;

void fragment() {
    float g = texture(gold, UV).r;
    vec2 p = UV * vec2(3., 4.);
    vec2 w = vec2(sin(p.x * 61. + 2.1 * sin(p.y * 23.)) + sin(p.y * 47. + 1.7 * sin(p.x * 31.)), sin(p.y * 57. + 2.3 * sin(p.x * 19.)) + sin(p.x * 43. + 1.9 * sin(p.y * 37.)));
    vec3 n = normalize(NORMAL + (TANGENT * w.x + BINORMAL * w.y) * .085);
    n = mat3(INV_VIEW_MATRIX) * n;
    vec3 eye = mat3(INV_VIEW_MATRIX) * VIEW;
    float key = pow(max(0., dot(n, normalize(eye + book_turn * vec3(-.47, .58, .66)))), 70.);
    float fill = pow(max(0., dot(n, normalize(eye + book_turn * vec3(.66, .38, .65)))), 70.);
    ALBEDO = vec3(1., .74, .30) * g * (key + fill * .6) * .85 * much;
    ALPHA = .004;
}
