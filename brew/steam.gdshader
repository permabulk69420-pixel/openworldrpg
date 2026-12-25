shader_type spatial;
render_mode unshaded, fog_disabled, blend_mix, depth_draw_never, cull_disabled, shadows_disabled;
// Steam off the pan. Each puff turns to face the eye.
uniform sampler2D puff : filter_linear_mipmap, repeat_disable;
uniform float much = 1.;
global uniform vec3 sky_light;
global uniform float dim;

void vertex() {
    float size = length(MODEL_MATRIX[0].xyz);
    float turn = float(INSTANCE_ID) * 2.4 + TIME * .15;
    VERTEX.xy = mat2(vec2(cos(turn), sin(turn)), vec2(-sin(turn), cos(turn))) * VERTEX.xy;
    MODELVIEW_MATRIX = VIEW_MATRIX * mat4(INV_VIEW_MATRIX[0] * size, INV_VIEW_MATRIX[1] * size, INV_VIEW_MATRIX[2] * size, MODEL_MATRIX[3]);
}

void fragment() {
    ALBEDO = sky_light * .62 * dim;
    ALPHA = texture(puff, UV).r * COLOR.a * much * .30;
}
