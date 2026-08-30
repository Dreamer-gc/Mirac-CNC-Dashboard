import { useRef, useEffect, Component, Suspense } from 'react';
import { Canvas, useFrame } from '@react-three/fiber';
import { useGLTF, OrbitControls } from '@react-three/drei';
import * as THREE from 'three';

// ─── Pre-load the GLB so it's cached immediately ───
useGLTF.preload('/digital_twin.glb');

// ─── Real GLB model component ───
function CNCModel({ machineState, spindleRpm }) {
  const { scene } = useGLTF('/digital_twin.glb');
  const groupRef    = useRef();
  const spindleRef  = useRef(null);
  const clonedScene = useRef(null);

  // Clone scene once so R3F strict mode doesn't double-render the same object
  useEffect(() => {
    clonedScene.current = scene.clone(true);

    clonedScene.current.traverse(child => {
      if (!child.isMesh) return;
      // Improve material quality
      if (child.material) {
        const mat = child.material.clone();
        mat.roughness = 0.55;
        mat.metalness = 0.4;
        child.material = mat;
        child.castShadow    = true;
        child.receiveShadow = true;
      }
      const name = child.name.toLowerCase();
      if (name.includes('spindle') || name.includes('chuck') || name.includes('rotor') || name.includes('shaft')) {
        spindleRef.current = child;
      }
    });
  }, [scene]);

  useFrame((_, delta) => {
    if (!groupRef.current) return;

    // Spindle rotation from live RPM
    if (spindleRef.current && spindleRpm > 0) {
      spindleRef.current.rotation.z += (spindleRpm / 60) * Math.PI * 2 * delta;
    }

    // State-based emissive tint
    if (!clonedScene.current) return;
    const tint =
      machineState === 'running' ? new THREE.Color(0.02, 0.07, 0.02) :
      machineState === 'faulted' ? new THREE.Color(0.09, 0.01, 0.01) :
      new THREE.Color(0, 0, 0);

    clonedScene.current.traverse(child => {
      if (child.isMesh && child.material) {
        child.material.emissive = tint;
      }
    });
  });

  if (!clonedScene.current) return null;

  return (
    <group ref={groupRef} position={[0, -0.3, 0]} scale={2.5} rotation={[0, -Math.PI / 6, 0]}>
      <primitive object={clonedScene.current} />
    </group>
  );
}

// ─── Fallback 3D placeholder (no GLB needed) ───
function PlaceholderLathe({ machineState }) {
  const spindleRef = useRef();

  useFrame((_, delta) => {
    if (spindleRef.current && machineState === 'running') {
      spindleRef.current.rotation.z += delta * 5;
    }
  });

  return (
    <group position={[0, -0.2, 0]} rotation={[0, -Math.PI / 6, 0]}>
      {/* Main bed */}
      <mesh position={[0, 0, 0]} castShadow receiveShadow>
        <boxGeometry args={[3.4, 0.22, 0.95]} />
        <meshStandardMaterial color="#9ca3af" metalness={0.5} roughness={0.5} />
      </mesh>
      {/* Headstock */}
      <mesh position={[-1.25, 0.36, 0]} castShadow>
        <boxGeometry args={[0.75, 0.52, 0.78]} />
        <meshStandardMaterial color="#6b7280" metalness={0.5} roughness={0.5} />
      </mesh>
      {/* Spindle */}
      <mesh ref={spindleRef} position={[-0.88, 0.36, 0]} rotation={[Math.PI / 2, 0, 0]}>
        <cylinderGeometry args={[0.19, 0.19, 0.1, 24]} />
        <meshStandardMaterial color="#374151" metalness={0.85} roughness={0.15} />
      </mesh>
      {/* Chuck jaws */}
      {[0, 1, 2].map(i => (
        <mesh key={i} position={[
          -0.87 + Math.cos(i * 2.094) * 0.13,
          0.36  + Math.sin(i * 2.094) * 0.13,
          0.01
        ]} castShadow>
          <boxGeometry args={[0.04, 0.07, 0.06]} />
          <meshStandardMaterial color="#1f2937" metalness={0.85} roughness={0.2} />
        </mesh>
      ))}
      {/* Workpiece */}
      <mesh position={[0.05, 0.36, 0]} rotation={[Math.PI / 2, 0, 0]} castShadow>
        <cylinderGeometry args={[0.1, 0.1, 1.2, 20]} />
        <meshStandardMaterial color="#d1d5db" metalness={0.65} roughness={0.3} />
      </mesh>
      {/* Tailstock */}
      <mesh position={[1.2, 0.36, 0]} castShadow>
        <boxGeometry args={[0.42, 0.52, 0.72]} />
        <meshStandardMaterial color="#6b7280" metalness={0.5} roughness={0.5} />
      </mesh>
      {/* Tool post */}
      <mesh position={[0.15, 0.5, 0.28]} castShadow>
        <boxGeometry args={[0.22, 0.32, 0.22]} />
        <meshStandardMaterial color="#374151" metalness={0.65} roughness={0.35} />
      </mesh>
      {/* Tool tip */}
      <mesh position={[0.15, 0.37, 0.09]} rotation={[Math.PI / 2, 0, 0]}>
        <coneGeometry args={[0.04, 0.15, 8]} />
        <meshStandardMaterial color="#fbbf24" metalness={0.92} roughness={0.08} />
      </mesh>
      {/* Way rails */}
      {[-0.36, 0.36].map((z, i) => (
        <mesh key={i} position={[0, 0.13, z]} castShadow>
          <boxGeometry args={[3.2, 0.05, 0.09]} />
          <meshStandardMaterial color="#6b7280" metalness={0.75} roughness={0.25} />
        </mesh>
      ))}
      {/* Status indicator */}
      <mesh position={[-1.8, 0.9, 0]}>
        <sphereGeometry args={[0.07, 16, 16]} />
        <meshStandardMaterial
          color={machineState === 'running' ? '#16a34a' : machineState === 'faulted' ? '#dc2626' : '#6b7280'}
          emissive={machineState === 'running' ? '#16a34a' : machineState === 'faulted' ? '#dc2626' : '#6b7280'}
          emissiveIntensity={machineState === 'running' ? 3 : 0.5}
        />
      </mesh>
    </group>
  );
}

// ─── Error Boundary (React class component — only way to catch render errors) ───
class GLBErrorBoundary extends Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false };
  }
  static getDerivedStateFromError() {
    return { hasError: true };
  }
  componentDidCatch(err) {
    console.warn('[TwinViewer] GLB load/render error, falling back to placeholder:', err.message);
  }
  render() {
    if (this.state.hasError) {
      return <PlaceholderLathe machineState={this.props.machineState} />;
    }
    return this.props.children;
  }
}

// ─── Scene contents ───
function SceneContents({ machineState, spindleRpm, axisX, axisZ }) {
  return (
    <>
      <ambientLight intensity={0.7} />
      <directionalLight position={[5, 8, 5]} intensity={1.4} castShadow shadow-mapSize={[1024, 1024]} />
      <directionalLight position={[-4, 4, -3]} intensity={0.5} />
      <pointLight position={[0, 5, 2]} intensity={0.4} color="#ffffff" />

      <GLBErrorBoundary machineState={machineState}>
        <Suspense fallback={<PlaceholderLathe machineState={machineState} />}>
          <CNCModel machineState={machineState} spindleRpm={spindleRpm} axisX={axisX} axisZ={axisZ} />
        </Suspense>
      </GLBErrorBoundary>

      {/* Floor plane removed to prevent intersecting with model */}
      <OrbitControls
        enablePan={false}
        minDistance={5}
        maxDistance={20}
        maxPolarAngle={Math.PI / 1.85}
        target={[0, 0, 0]}
      />
    </>
  );
}

// ─── Main export ───
export default function TwinViewer({ data, machineState, connected }) {
  const spindleRpm = data?.spindle?.speed  ?? 0;
  const axisX      = data?.axes?.x?.value  ?? 0;
  const axisZ      = data?.axes?.z?.value  ?? 0;

  const stateLabel = {
    running: 'CNC Lathe — Running',
    faulted: 'CNC Lathe — Faulted',
    warning: 'CNC Lathe — Warning',
    idle:    'CNC Lathe Digital Twin View',
  }[machineState] ?? 'CNC Lathe Digital Twin View';

  return (
    <div className="twin-viewport">
      <div className="twin-label">CNC LATHE DIGITAL TWIN VIEW</div>

      <Canvas
        camera={{ position: [0, 4, 10], fov: 50 }}
        shadows={{ type: THREE.PCFShadowMap }}
        gl={{ antialias: true, alpha: false }}
        scene={{ background: new THREE.Color('#f3f4f6') }}
        style={{ width: '100%', height: '100%' }}
      >
        <SceneContents
          machineState={machineState}
          spindleRpm={spindleRpm}
          axisX={axisX}
          axisZ={axisZ}
        />
      </Canvas>

      {/* State badge */}
      <div className={`twin-state-badge state-${machineState}`}>
        {stateLabel}
      </div>

      {/* Connection lost overlay */}
      {!data?.data_sources?.plc && (
        <div className="conn-lost">
          <div className="conn-lost-icon">⚠</div>
          <div className="conn-lost-title">MACHINE OFFLINE</div>
          <div className="conn-lost-sub">Awaiting connection to CNC Lathe…</div>
        </div>
      )}
    </div>
  );
}
