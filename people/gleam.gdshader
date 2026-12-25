shader_type spatial;
render_mode unshaded, fog_disabled, blend_add, depth_draw_never, shadows_disabled, cull_disabled;
// A glint: a small star that always looks at you.
uniform float much = 0.;

void vertex() {
    vec3 at = MODEL_MATRIX[3].xyz;
    vec3 to = normalize(MAIN_CAM_INV_VIEW_MATRIX[3].xyz - at);
    vec3 x = normalize(cross(vec3(0., 1., 0.), to));
    VERTEX = at + (x * VERTEX.x + cross(to, x) * VERTEX.y) * (.35 + .65 * much) + to * .03;
    POSITION = PROJECTION_MATRIX * VIEW_MATRIX * vec4(VERTEX, 1.);
}

void fragment() {
    vec2 p = abs(UV * 2. - 1.);
    float star = max(0., 1. - length(p) * 1.05) * (.018 / (p.x + .02) + .018 / (p.y + .02)) + .8 * exp(-dot(p, p) * 60.);
    ALBEDO = vec3(1., .96, .86) * clamp(star, 0., 1.6) * much;
}
