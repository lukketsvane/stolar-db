// Andrew's monotone chain on projected points. Under orthographic projection
// the convex outline of the vertices is also the outline of their 3D hull.
export function outline(points) {
  const sorted = [...points].sort(([x,y],[a,b]) => x-a || y-b);
  const hull = [];
  const turn = (a,b,c) => (b[0]-a[0])*(c[1]-a[1]) - (b[1]-a[1])*(c[0]-a[0]);
  // Skip coincident projections before constructing the upper and lower chains.
  const unique = sorted.filter(([x,y], i) => !i || x !== sorted[i-1][0] || y !== sorted[i-1][1]);
  if (unique.length <= 2) return unique;
  function walk(chain) {
    const start = hull.length;
    for (const point of chain) {
      while (hull.length >= start + 2 && turn(hull.at(-2), hull.at(-1), point) <= 0) hull.pop();
      hull.push(point);
    }
    hull.pop();
  }
  walk(unique);
  walk(unique.reverse());
  return hull;
}
