shader_type canvas_item;
// The map as far as it is known. TEXTURE is the page before one has been anywhere, `known` the page with everything on it.
// Its alpha says how late each spot shows, which leaves a ragged edge.
uniform sampler2D known : filter_linear, repeat_disable;
uniform sampler2D been : filter_linear, repeat_disable; // where one has been, over the whole world
uniform vec4 onto = vec4(0., 0., 1., 1.); // from the page to there: added, then multiplied

void fragment() {
    vec4 all = texture(known, UV);
    float b = texture(been, UV * onto.zw + onto.xy).r;
    float late = all.a * .60;
    COLOR = vec4(mix(texture(TEXTURE, UV).rgb, all.rgb, smoothstep(late, late + .38, b)), 1.);
}
