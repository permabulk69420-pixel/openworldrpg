// The woods on the hills round the valley, where nobody walks. Only their tops can be seen from down here, so the ground is
// raised to under the crowns: it hides all that stands behind it, which else would be drawn forty times over.
uniform vec4 valley = vec4(0.); // corner and size of the land that one can walk on
float rise(vec2 p) {
    if (valley.z <= 0.) {
        return 0.;
    }
    vec2 out_ = max(max(valley.xy - p, p - valley.xy - valley.zw), 0.);
    float far = length(out_);
    return 9. * smoothstep(40., 120., far) * smoothstep(940., 840., far);
}
