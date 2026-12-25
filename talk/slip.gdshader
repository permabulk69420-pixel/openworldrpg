shader_type spatial;
render_mode unshaded, fog_disabled, blend_mix, depth_draw_never, cull_disabled, shadows_disabled;
// A slip of vellum with a torn edge. It has its own light, so that it can be read at any hour.
uniform sampler2D page : filter_linear, repeat_disable;
uniform sampler2D skin : filter_linear, repeat_disable; // a clean part of a page of the book
uniform float much = 1.;
uniform float tall = .64; // for one of width
global uniform float dim; // while the book is open

void fragment() {
    vec2 d = min(UV, 1. - UV) * vec2(1., tall);
    float along = d.x < d.y ? UV.y * tall + step(.5, UV.x) * 3.1 : UV.x + step(.5, UV.y) * 5.7;
    float torn = .0030 * sin(along * 31. + 2. * sin(along * 11.)) + .0016 * sin(along * 83. + 1.7) + .0010 * sin(along * 197. + 3. * sin(along * 61.));
    float edge = min(d.x, d.y) - .008 + torn;
    vec3 c = texture(skin, vec2(.20, .40) + UV * vec2(.62, .30)).rgb;
    c *= .82 + .18 * smoothstep(0., .05, edge);
    c = mix(c * vec3(.55, .42, .28), c, smoothstep(0., .008, edge));
    vec4 t = texture(page, UV);
    c = mix(c, t.rgb / max(t.a, .001), t.a);
    ALBEDO = c * .96 * dim;
    ALPHA = smoothstep(-.001, .002, edge) * much;
}
