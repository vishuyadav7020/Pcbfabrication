/**
 * Interactive 3D preview of an STL/OBJ model (three.js, loaded lazily).
 * Drag to rotate, scroll/pinch to zoom. Shows the build-plate grid and fits the camera.
 */
import { useEffect, useRef, useState } from "react";

import { MATERIAL_COLOUR } from "~/lib/print/types";

type Props = {
  data: ArrayBuffer | null;
  filename: string;
  colour: string;
  dims?: { x: number; y: number; z: number } | null;
  className?: string;
};

type Scene = {
  setColour: (hex: string, clear: boolean) => void;
  dispose: () => void;
};

export function ModelViewer({ data, filename, colour, dims, className }: Props) {
  const host = useRef<HTMLDivElement>(null);
  const scene = useRef<Scene | null>(null);
  const [state, setState] = useState<"idle" | "loading" | "ready" | "error">("idle");

  useEffect(() => {
    if (!data || !host.current) return;
    let cancelled = false;
    setState("loading");
    (async () => {
      try {
        const THREE = await import("three");
        const { OrbitControls } = await import("three/examples/jsm/controls/OrbitControls.js");
        const isObj = /\.obj$/i.test(filename);
        let geometry: import("three").BufferGeometry;
        if (isObj) {
          const { OBJLoader } = await import("three/examples/jsm/loaders/OBJLoader.js");
          const group = new OBJLoader().parse(new TextDecoder().decode(data));
          const { mergeGeometries } = await import("three/examples/jsm/utils/BufferGeometryUtils.js");
          const parts: import("three").BufferGeometry[] = [];
          group.traverse((o) => {
            const mesh = o as import("three").Mesh;
            if (mesh.isMesh) parts.push((mesh.geometry as import("three").BufferGeometry).toNonIndexed());
          });
          parts.forEach((g) => Object.keys(g.attributes).forEach((k) => k !== "position" && g.deleteAttribute(k)));
          geometry = mergeGeometries(parts) ?? new THREE.BufferGeometry();
        } else {
          const { STLLoader } = await import("three/examples/jsm/loaders/STLLoader.js");
          geometry = new STLLoader().parse(data);
        }
        if (cancelled || !host.current) return;
        geometry.computeVertexNormals();
        geometry.computeBoundingBox();
        const box = geometry.boundingBox!;
        const size = new THREE.Vector3();
        box.getSize(size);
        const centre = new THREE.Vector3();
        box.getCenter(centre);
        // Model files are usually Z-up; three.js is Y-up. Sit the part on the plate.
        geometry.translate(-centre.x, -centre.y, -box.min.z);
        geometry.rotateX(-Math.PI / 2);

        const el = host.current;
        const width = el.clientWidth;
        const height = el.clientHeight;
        const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
        renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
        renderer.setSize(width, height);
        el.innerHTML = "";
        el.appendChild(renderer.domElement);

        const s = new THREE.Scene();
        const material = new THREE.MeshStandardMaterial({ color: 0x888888, roughness: 0.55, metalness: 0.05 });
        const mesh = new THREE.Mesh(geometry, material);
        s.add(mesh);
        s.add(new THREE.HemisphereLight(0xffffff, 0x445566, 1.6));
        const sun = new THREE.DirectionalLight(0xffffff, 1.4);
        sun.position.set(1, 2, 1.5);
        s.add(sun);

        const span = Math.max(size.x, size.y, size.z, 1);
        const gridSize = Math.ceil((span * 1.6) / 10) * 10;
        const grid = new THREE.GridHelper(gridSize, gridSize / 10, 0xb5652a, 0x8a9a8f);
        (grid.material as import("three").Material).opacity = 0.35;
        (grid.material as import("three").Material).transparent = true;
        s.add(grid);

        const camera = new THREE.PerspectiveCamera(35, width / height, span / 100, span * 50);
        camera.position.set(span * 1.6, span * 1.3, span * 1.9);
        const controls = new OrbitControls(camera, renderer.domElement);
        controls.target.set(0, size.z / 2, 0);
        controls.enableDamping = true;
        controls.update();

        let frame = 0;
        const loop = () => {
          frame = requestAnimationFrame(loop);
          controls.update();
          renderer.render(s, camera);
        };
        loop();
        const ro = new ResizeObserver(() => {
          const w = el.clientWidth, h = el.clientHeight;
          if (!w || !h) return;
          renderer.setSize(w, h);
          camera.aspect = w / h;
          camera.updateProjectionMatrix();
        });
        ro.observe(el);

        scene.current = {
          setColour: (hex, clear) => {
            material.color.set(hex);
            material.transparent = clear;
            material.opacity = clear ? 0.7 : 1;
            material.needsUpdate = true;
          },
          dispose: () => {
            cancelAnimationFrame(frame);
            ro.disconnect();
            controls.dispose();
            geometry.dispose();
            material.dispose();
            renderer.dispose();
            el.innerHTML = "";
          },
        };
        scene.current.setColour(MATERIAL_COLOUR[colour] ?? "#8a8f94", colour === "clear");
        setState("ready");
      } catch {
        if (!cancelled) setState("error");
      }
    })();
    return () => {
      cancelled = true;
      scene.current?.dispose();
      scene.current = null;
    };
  }, [data, filename]);

  useEffect(() => {
    scene.current?.setColour(MATERIAL_COLOUR[colour] ?? "#8a8f94", colour === "clear");
  }, [colour]);

  const label = dims
    ? `3D preview of your model, ${dims.x} by ${dims.y} by ${dims.z} millimetres. Drag to rotate, scroll to zoom.`
    : "3D preview of your model";

  return (
    <figure className={`card overflow-hidden ${className ?? ""}`}>
      <div className="flex items-center justify-between border-b border-line px-4 py-2">
        <figcaption className="text-sm font-semibold">3D preview</figcaption>
        {dims && <span className="spec text-xs text-muted">{dims.x} × {dims.y} × {dims.z} mm</span>}
      </div>
      <div className="relative aspect-[4/3] bg-[radial-gradient(circle_at_50%_40%,var(--surface)_0%,var(--surface-2)_100%)]">
        <div ref={host} role="img" aria-label={label} className="absolute inset-0 cursor-grab active:cursor-grabbing" />
        {state === "loading" && <p role="status" className="absolute inset-0 grid place-items-center text-sm text-muted">Loading 3D preview…</p>}
        {state === "error" && <p className="absolute inset-0 grid place-items-center p-4 text-center text-sm text-muted">We couldn't draw a preview of this model, but you can still get a price.</p>}
        {state === "idle" && <p className="absolute inset-0 grid place-items-center text-sm text-muted">Upload an STL or OBJ to see it here.</p>}
      </div>
      {state === "ready" && <p className="border-t border-line px-4 py-1.5 text-xs text-muted">Drag to rotate · scroll or pinch to zoom</p>}
    </figure>
  );
}
