import { useEffect, useRef, useState, type MutableRefObject } from "react";
import * as THREE from "three";

/* AI Core : une signature visuelle (elle n'illustre aucune donnée réelle).
   Les mêmes particules prennent quatre formes selon le défilement :
   0 noyau · 1 flux de transactions · 2 forêt d'arbres · 3 ligne de seuil.
   Toute l'animation est calculée sur la carte graphique (shaders GLSL). */

const vertexShader = /* glsl */ `
  attribute vec3 aStream; attribute vec3 aForest; attribute vec3 aGate;
  attribute float aSeed; attribute float aRisk;
  uniform float uTime, uStage, uWarp, uRatio; uniform vec2 uMouse;
  varying float vRisk; varying float vGlow;

  void main() {
    // forme 0 : noyau en rotation, couches à vitesses différentes
    float angle = uTime * (0.05 + 0.1 * step(length(position), 1.6));
    mat2 spin = mat2(cos(angle), -sin(angle), sin(angle), cos(angle));
    vec3 core = position; core.xz = spin * core.xz;
    core *= 1.0 + 0.025 * sin(uTime * 1.4 + aSeed * 40.0);
    // forme 1 : les particules défilent de gauche à droite
    vec3 flow = aStream;
    flow.x = mod(aStream.x + uTime * (0.5 + aSeed * 0.9) + 5.0, 10.0) - 5.0;
    flow.y += 0.12 * sin(flow.x * 1.3 + aSeed * 20.0);
    // forme 3 : à droite de la porte, les points à risque sont déviés vers le haut
    vec3 gate = aGate;
    gate.x = mod(aGate.x + uTime * 0.7 + 5.0, 10.0) - 5.0;
    gate.y += aRisk * smoothstep(-0.3, 1.8, gate.x) * 2.1;

    vec3 p = mix(core, flow, smoothstep(0.0, 1.0, uStage));
    p = mix(p, aForest, smoothstep(1.0, 2.0, uStage));
    p = mix(p, gate, smoothstep(2.0, 3.0, uStage));
    p.xy += uMouse * (0.12 + 0.18 * aSeed);
    p *= 1.0 + uWarp * (1.5 + aSeed * 4.0);          // plongée vers le Command Center

    vec4 view = modelViewMatrix * vec4(p, 1.0);
    gl_Position = projectionMatrix * view;
    gl_PointSize = uRatio * (1.2 + aSeed * 2.2 + aRisk * 3.0) * (7.0 / -view.z);
    vRisk = aRisk; vGlow = smoothstep(11.0, 5.0, -view.z);
  }`;

const fragmentShader = /* glsl */ `
  uniform float uWarp; varying float vRisk; varying float vGlow;
  void main() {
    float d = length(gl_PointCoord - 0.5);
    if (d > 0.5) discard;
    vec3 color = mix(mix(vec3(0.42, 0.28, 0.95), vec3(0.13, 0.83, 0.93), vGlow), vec3(0.98, 0.27, 0.40), vRisk);
    gl_FragColor = vec4(color, smoothstep(0.5, 0.05, d) * (0.35 + 0.6 * vGlow) * (1.0 - uWarp));
  }`;

const heartVertex = /* glsl */ `
  uniform float uTime; varying vec3 vNormal; varying vec3 vView; varying float vWave;
  void main() {
    float wave = sin(position.x * 4.0 + uTime * 1.3) * sin(position.y * 5.0 - uTime) * sin(position.z * 4.0 + uTime * 0.7);
    vec3 p = position + normal * wave * 0.12;
    vec4 view = modelViewMatrix * vec4(p, 1.0);
    vNormal = normalize(normalMatrix * normal); vView = -view.xyz; vWave = wave;
    gl_Position = projectionMatrix * view;
  }`;

const heartFragment = /* glsl */ `
  uniform float uFade; varying vec3 vNormal; varying vec3 vView; varying float vWave;
  void main() {
    float rim = pow(1.0 - abs(dot(normalize(vNormal), normalize(vView))), 2.2);
    vec3 color = mix(vec3(0.55, 0.36, 0.96), vec3(0.13, 0.83, 0.93), rim + vWave);
    gl_FragColor = vec4(color, (rim * 0.85 + 0.04) * uFade);
  }`;

/** Positions des quatre formes, calculées une seule fois sur le processeur. */
function buildGeometry(count: number) {
  const core = new Float32Array(count * 3), stream = new Float32Array(count * 3);
  const forest = new Float32Array(count * 3), gate = new Float32Array(count * 3);
  const seed = new Float32Array(count), risk = new Float32Array(count);
  let state = 7;                                     // générateur déterministe : même image à chaque fois
  const rand = () => (state = (state * 16807) % 2147483647) / 2147483647;

  // Segments de sept arbres binaires de profondeur 4
  const edges: [number, number, number, number, number][] = [];
  for (let t = 0; t < 7; t++) {
    const rootX = (t - 3) * 1.25, z = (t % 2) * -1.2;
    const grow = (x: number, y: number, spread: number, depth: number) => {
      if (depth === 4) return;
      for (const side of [-1, 1]) {
        edges.push([x, y, x + side * spread, y - 0.72, z]);
        grow(x + side * spread, y - 0.72, spread * 0.52, depth + 1);
      }
    };
    grow(rootX, 1.5 - (t % 2) * 0.35, 0.34, 0);
  }

  for (let i = 0; i < count; i++) {
    const u = rand() * 2 - 1, theta = rand() * Math.PI * 2, ring = Math.sqrt(1 - u * u);
    const layer = i % 5 === 0 ? 1.25 : i % 5 === 1 ? 2.45 : 1.9;
    const r = layer + (rand() - 0.5) * 0.12;
    core.set([ring * Math.cos(theta) * r, u * r, ring * Math.sin(theta) * r], i * 3);
    const lane = Math.floor(rand() * 9) - 4;
    stream.set([rand() * 10 - 5, lane * 0.36 + (rand() - 0.5) * 0.08, (rand() - 0.5) * 2.4], i * 3);
    const [x1, y1, x2, y2, z] = edges[Math.floor(rand() * edges.length)];
    const k = rand();
    forest.set([x1 + (x2 - x1) * k + (rand() - 0.5) * 0.03, y1 + (y2 - y1) * k, z + (rand() - 0.5) * 0.05], i * 3);
    gate.set([rand() * 10 - 5, -0.9 + (rand() - 0.5) * 0.9, (rand() - 0.5) * 1.6], i * 3);
    seed[i] = rand();
    risk[i] = rand() < 0.018 ? 1 : 0;
  }
  const geometry = new THREE.BufferGeometry();
  geometry.setAttribute("position", new THREE.BufferAttribute(core, 3));
  geometry.setAttribute("aStream", new THREE.BufferAttribute(stream, 3));
  geometry.setAttribute("aForest", new THREE.BufferAttribute(forest, 3));
  geometry.setAttribute("aGate", new THREE.BufferAttribute(gate, 3));
  geometry.setAttribute("aSeed", new THREE.BufferAttribute(seed, 1));
  geometry.setAttribute("aRisk", new THREE.BufferAttribute(risk, 1));
  return geometry;
}

/** stage et warp sont des refs : le défilement ne provoque aucun rendu React. */
export default function AICore({ stage, warp, centered }: {
  stage?: MutableRefObject<number>; warp?: MutableRefObject<boolean>; centered?: MutableRefObject<boolean>;
}) {
  const host = useRef<HTMLDivElement>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    const element = host.current;
    if (!element) return;
    let renderer: THREE.WebGLRenderer;
    try {
      renderer = new THREE.WebGLRenderer({ antialias: false, alpha: true, powerPreference: "high-performance" });
    } catch {
      setFailed(true);
      return;
    }
    const ratio = Math.min(window.devicePixelRatio, 1.6);
    renderer.setPixelRatio(ratio);
    element.appendChild(renderer.domElement);
    const scene = new THREE.Scene();
    const camera = new THREE.PerspectiveCamera(42, 1, 0.1, 60);
    const world = new THREE.Group();
    scene.add(world);

    const uniforms = {
      uTime: { value: 0 }, uStage: { value: 0 }, uWarp: { value: 0 }, uRatio: { value: ratio },
      uMouse: { value: new THREE.Vector2() }, uFade: { value: 1 },
    };
    const additive = { transparent: true, depthWrite: false, blending: THREE.AdditiveBlending };
    const points = new THREE.Points(buildGeometry(window.innerWidth < 700 ? 6000 : 15000),
      new THREE.ShaderMaterial({ uniforms, vertexShader, fragmentShader, ...additive }));
    points.frustumCulled = false;
    const heart = new THREE.Mesh(new THREE.IcosahedronGeometry(0.82, 24),
      new THREE.ShaderMaterial({ uniforms, vertexShader: heartVertex, fragmentShader: heartFragment, ...additive }));
    const lattice = new THREE.LineSegments(new THREE.WireframeGeometry(new THREE.IcosahedronGeometry(1.32, 2)),
      new THREE.LineBasicMaterial({ color: "#8b5cf6", opacity: 0.16, ...additive }));
    world.add(points, heart, lattice);

    const orbits = [2.75, 3.15, 3.55].map((radius, i) => {
      const ring = new THREE.Group();
      const material = new THREE.MeshBasicMaterial({ color: i === 1 ? "#8b5cf6" : "#22d3ee", opacity: 0.22, ...additive });
      ring.add(new THREE.Mesh(new THREE.TorusGeometry(radius, 0.004, 6, 200), material));
      const comet = new THREE.Mesh(new THREE.TorusGeometry(radius, 0.016, 6, 60, 0.55),
        new THREE.MeshBasicMaterial({ color: "#bff6ff", opacity: 0.75, ...additive }));
      ring.add(comet);
      // inclinaisons choisies pour qu'aucun anneau ne soit vu exactement par la tranche
      const [rx, ry] = [[1.2, 0.18], [1.0, -0.5], [1.32, 0.62]][i];
      ring.rotation.set(rx, ry, 0);
      world.add(ring);
      return { comet, material, speed: 0.5 - i * 0.12 };
    });

    const mouse = new THREE.Vector2();
    const onMove = (e: PointerEvent) => mouse.set(e.clientX / window.innerWidth - 0.5, 0.5 - e.clientY / window.innerHeight);
    window.addEventListener("pointermove", onMove);

    let wide = true;
    const resize = () => {
      const { clientWidth: w, clientHeight: h } = element;
      if (!w || !h) return;
      renderer.setSize(w, h);
      camera.aspect = w / h;
      wide = camera.aspect > 1.15;
      camera.position.z = wide ? 9 : Math.min(16, 9 / camera.aspect);
      camera.updateProjectionMatrix();
    };
    const observer = new ResizeObserver(resize);
    observer.observe(element);

    const reduced = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    renderer.setAnimationLoop((ms) => {
      const t = reduced ? 3 : ms / 1000;
      const target = stage?.current ?? 0;
      uniforms.uStage.value += (target - uniforms.uStage.value) * (reduced ? 1 : 0.07);
      uniforms.uTime.value = t;
      uniforms.uWarp.value += ((warp?.current ? 1 : 0) - uniforms.uWarp.value) * 0.07;
      uniforms.uMouse.value.lerp(mouse, 0.04);
      const calm = Math.max(0, 1 - uniforms.uStage.value);     // 1 sur le noyau, 0 ensuite
      uniforms.uFade.value = calm * (1 - uniforms.uWarp.value);
      world.position.x = wide && !centered?.current ? 2.1 * (warp?.current ? 1 - uniforms.uWarp.value : 1) : 0;
      world.position.y = wide ? 0 : 2.4;   // écran étroit : le noyau au-dessus du texte
      world.rotation.y = mouse.x * 0.35 * calm;
      orbits.forEach((o) => {
        o.comet.rotation.z = t * o.speed * 2;
        o.material.opacity = 0.22 * calm;
        (o.comet.material as THREE.MeshBasicMaterial).opacity = 0.75 * calm;
      });
      lattice.rotation.set(t * 0.07, -t * 0.11, 0);
      (lattice.material as THREE.LineBasicMaterial).opacity = 0.16 * calm;
      renderer.render(scene, camera);
    });

    return () => {
      renderer.setAnimationLoop(null);
      observer.disconnect();
      window.removeEventListener("pointermove", onMove);
      scene.traverse((object) => {
        const mesh = object as THREE.Mesh;
        mesh.geometry?.dispose();
        (mesh.material as THREE.Material | undefined)?.dispose();
      });
      renderer.dispose();
      renderer.domElement.remove();
    };
  }, [stage, warp, centered]);

  return (
    <div ref={host} className="h-full w-full" aria-hidden>
      {failed && <img src="/favicon.svg" alt="" className="absolute right-[12%] top-1/3 h-64 w-64 opacity-60" />}
    </div>
  );
}
