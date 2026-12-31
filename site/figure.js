// Orthographic projection of an undulating torus. Each meridian twists the
// elliptical section a little further. The two grids follow the surface.
(() => {
  const canvas = document.querySelector(".figure canvas");
  const ctx = canvas.getContext("2d");
  if (!ctx) return;
  const {cos, sin, PI} = Math;
  const rows = 192, columns = 112;
  const scale = 2.5;
  canvas.width = 600 * scale;
  canvas.height = 500 * scale;
  ctx.scale(scale, scale);

  function point(u, v) {
    const a = 1.5 * u + .72;
    const r = 136 + 17 * cos(3*u + .4) + 80 * cos(v)*cos(a) - 41 * sin(v)*sin(a);
    const z = 63 * sin(3*u + .4) + 80 * cos(v)*sin(a) + 41 * sin(v)*cos(a);
    const x = r * cos(u), y = r * sin(u);
    const h = y*cos(.69) - z*sin(.69);
    return [
      302 + 1.09 * (x*cos(.54) + h*sin(.54)),
      245 + 1.09 * (h*cos(.54) - x*sin(.54)),
      y*sin(.69) + z*cos(.69)
    ];
  }

  const tiles = [];
  let previous;
  for (let i = 0; i <= rows; i++) {
    const row = Array.from({length: columns + 1}, (_, j) =>
      point(2*PI*i/rows, 2*PI*j/columns));
    if (previous) for (let j = 0; j < columns; j++) {
      const [a,b,c,d] = [previous[j], row[j], row[j+1], previous[j+1]];
      const nx = (b[1]-a[1])*(d[2]-a[2]) - (b[2]-a[2])*(d[1]-a[1]);
      const ny = (b[2]-a[2])*(d[0]-a[0]) - (b[0]-a[0])*(d[2]-a[2]);
      const nz = (b[0]-a[0])*(d[1]-a[1]) - (b[1]-a[1])*(d[0]-a[0]);
      if (nz < 0) continue;
      const depth = (a[2]+b[2]+c[2]+d[2])/4;
      const light = (.37*nx - .71*ny + .6*nz)/Math.hypot(nx,ny,nz);
      tiles.push({a,b,c,d,depth,light});
    }
    previous = row;
  }

  const shadow = ctx.createRadialGradient(300,0,0,300,0,196);
  shadow.addColorStop(0,"#3854d42e");
  shadow.addColorStop(1,"#3854d400");
  ctx.save();
  ctx.translate(0,450);
  ctx.scale(1,.18);
  ctx.fillStyle = shadow;
  ctx.fillRect(0,-200,600,400);
  ctx.restore();

  ctx.lineJoin = "round";
  for (const {a,b,c,d,depth,light} of tiles.sort((a,b) => a.depth-b.depth)) {
    const hue = 230 + 12*sin(a[0]/84 + a[1]/145) - depth/40;
    const value = Math.min(97, 69 + light*23 + depth*.058);
    ctx.beginPath();
    ctx.moveTo(a[0],a[1]);
    for (const p of [b,c,d]) ctx.lineTo(p[0],p[1]);
    ctx.closePath();
    ctx.fillStyle = ctx.strokeStyle = 'hsl(' + hue + ', 93%, ' + value + '%)';
    ctx.lineWidth = .85;
    ctx.fill();
    ctx.stroke();
    ctx.strokeStyle = "rgba(35,56,190,.52)";
    ctx.lineWidth = .57;
    ctx.stroke();
    ctx.beginPath();
    ctx.moveTo(a[0],a[1]);
    ctx.lineTo(b[0],b[1]);
    ctx.strokeStyle = "rgba(39,56,204,.56)";
    ctx.lineWidth = .9;
    ctx.stroke();
  }
})();
