// What a room looks like from its middle, by day and by night (tools/around.gd): metal, glaze, glass and polished wood show it.
uniform samplerCube around_day : source_color, filter_linear_mipmap;
uniform samplerCube around_night : source_color, filter_linear_mipmap;
uniform vec3 around_at = vec3(0., 1.5, 0.); // where it was seen from, in the room's own frame, and the box the room is
uniform vec3 around_low = vec3(-4., 0., -4.);
uniform vec3 around_high = vec3(4., 3., 4.);

// `p` and `r` in the room's frame: where one looks at, and which way the look goes on from there.
vec3 mirrored(vec3 p, vec3 r, float rough, float dark) {
    // The walls are near, so it matters where one stands.
    vec3 s = max(((r.x > 0. ? around_high.x : around_low.x) - p.x) / (abs(r.x) < .001 ? .001 : r.x), .05) * vec3(1., 0., 0.)
        + max(((r.y > 0. ? around_high.y : around_low.y) - p.y) / (abs(r.y) < .001 ? .001 : r.y), .05) * vec3(0., 1., 0.)
        + max(((r.z > 0. ? around_high.z : around_low.z) - p.z) / (abs(r.z) < .001 ? .001 : r.z), .05) * vec3(0., 0., 1.);
    vec3 to = p + r * min(s.x, min(s.y, s.z)) - around_at;
    float far = sqrt(rough) * 6.2;
    vec3 c = mix(textureLod(around_day, to, far).rgb, textureLod(around_night, to, far).rgb, dark);
    // The picture is of what the eye makes of the light: back to the light itself, so that flames are bright.
    c *= 1. + 3.2 * c * c;
    // Everything in there is yellow with candles already, and so is the metal: twice would be too much.
    return mix(c, vec3(dot(c, vec3(.3, .55, .15))), .22);
}
