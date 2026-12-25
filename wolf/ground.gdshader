shader_type spatial;
render_mode specular_disabled;

uniform sampler2DArray grain : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
varying vec2 at;
void vertex() {
    at = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xz;
}
void fragment() {
    vec4 grass = texture(grain, vec3(at * .42, 2.));
    vec4 dirt = texture(grain, vec3(at.yx * .39, 3.));
    vec4 meadow = texture(grain, vec3(at * .092, 6.));
    float track = abs(at.x + .49*sin(.89*at.y));
    float bare = 1. - smoothstep(.21, 2.79, track);
    float path = smoothstep(.39, .78, bare + dirt.a - grass.a + .4 * (meadow.a - .5));
    float shade = smoothstep(3., 12., length(at) + (meadow.a - .5)*4.);
    ALBEDO = mix(mix(grass.rgb, meadow.rgb, .32), dirt.rgb, path) * (1. - .55*shade);
    ROUGHNESS = 1.;
}
