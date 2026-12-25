shader_type spatial;
render_mode unshaded, fog_disabled, cull_disabled, skip_vertex_transform;
// Only for the test in player/log.gd: the leaves as whole cards, to see what cutting them out costs.
#define LEVEL 2
#define WHOLE
#include "leaf.gdshaderinc"
