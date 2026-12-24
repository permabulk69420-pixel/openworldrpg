// The bow is modelled straight. Its limbs are bent here into arcs, and the string, which is the part with green in its
// colour, runs from one tip to the other by way of the nock. combat/archery.gd works out the same arcs.
uniform float curve = .7;
uniform vec3 nock = vec3(0., 0., .155);
const float STIFF = .07;
const float LIMB = .665;

void vertex() {
    float side = VERTEX.y < 0. ? -1. : 1.;
    float a = abs(VERTEX.y);
    if (COLOR.g > .5) {
        float whole = curve * LIMB;
        vec3 tip = vec3(0., (STIFF + sin(whole) / curve) * side, (1. - cos(whole)) / curve + .005);
        vec3 way = normalize(tip - nock) * side;
        vec3 x = normalize(cross(way, vec3(0., 0., 1.)));
        vec3 z = cross(x, way);
        VERTEX = mix(nock, tip, min(a / (STIFF + LIMB), 1.)) + x * VERTEX.x + z * VERTEX.z;
        NORMAL = normalize(x * NORMAL.x + way * NORMAL.y + z * NORMAL.z);
        TANGENT = normalize(x * TANGENT.x + way * TANGENT.y + z * TANGENT.z);
        BINORMAL = cross(NORMAL, TANGENT);
    } else if (a > STIFF) {
        float turned = curve * (a - STIFF);
        vec3 along = vec3(0., cos(turned), sin(turned) * side); // the way +y goes now
        vec3 z = vec3(0., -sin(turned) * side, cos(turned));
        VERTEX = vec3(VERTEX.x, (STIFF + sin(turned) / curve) * side, (1. - cos(turned)) / curve) + z * VERTEX.z;
        NORMAL = vec3(NORMAL.x, 0., 0.) + along * NORMAL.y + z * NORMAL.z;
        TANGENT = vec3(TANGENT.x, 0., 0.) + along * TANGENT.y + z * TANGENT.z;
        BINORMAL = vec3(BINORMAL.x, 0., 0.) + along * BINORMAL.y + z * BINORMAL.z;
    }
}
