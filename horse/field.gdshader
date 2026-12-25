shader_type spatial;
render_mode specular_disabled;

// Worn track, sand inside the paddock and grass beyond the rails.
uniform sampler2DArray grain : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
varying vec2 at;
void vertex() {
    at = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xz;
}
void fragment() {
    vec4 grass = texture(grain, vec3(at * .42, 2.));
    vec4 dirt = texture(grain, vec3(at.yx * .39, 3.));
    vec4 meadow = texture(grain, vec3(at * .092, 6.));
    float track = abs(length(at * vec2(1.38, 1.)) - 29.);
    float bare = max(1. - smoothstep(1., 4., track), 1. - smoothstep(1., 4., length(at)));
    float path = smoothstep(.33, .72, bare + dirt.a - grass.a + .42 * (meadow.a - .5));
    ALBEDO = mix(mix(grass.rgb, meadow.rgb, .3), dirt.rgb, path);
    ROUGHNESS = 1.;
}
