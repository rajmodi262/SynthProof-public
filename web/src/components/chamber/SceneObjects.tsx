/* The three.js objects inside the privacy chamber's Canvas. Each takes what to draw as props;
 * the mapping from the release to those props lives in ./mapping.ts. */
import { useEffect, useMemo, useRef } from 'react'
import { useFrame, useThree } from '@react-three/fiber'
import { OrbitControls } from '@react-three/drei'
import * as THREE from 'three'
import type { Cloud, Point3 } from '@/types'
import { CAPACITY } from './palette'
import type { CameraView } from './types'

/** Reliably projected point cloud layer with direct buffer allocation */
export function PointCloudLayer({
  points,
  color,
  size,
  opacity,
  visible,
  offsetX = 0,
  texture,
  onClick,
}: {
  points: Point3[]
  color: THREE.Color
  size: number
  opacity: number
  visible: boolean
  offsetX?: number
  texture?: THREE.Texture | null
  onClick?: () => void
}) {
  const geomRef = useRef<THREE.BufferGeometry>(null)
  const count = Math.min(points.length, CAPACITY)

  const positions = useMemo(() => {
    const out = new Float32Array(count * 3)
    if (!points || !points.length) return out
    for (let i = 0; i < count; i++) {
      const p = points[i % points.length]
      out[i * 3] = p[0] + offsetX
      out[i * 3 + 1] = p[1]
      out[i * 3 + 2] = p[2]
    }
    return out
  }, [points, count, offsetX])

  useEffect(() => {
    if (geomRef.current && count > 0) {
      geomRef.current.setAttribute('position', new THREE.BufferAttribute(positions, 3))
      geomRef.current.computeBoundingSphere()
    }
  }, [positions, count])

  if (!visible || count === 0) return null

  return (
    <points
      visible={visible}
      onClick={(e) => {
        e.stopPropagation()
        onClick?.()
      }}
    >
      <bufferGeometry ref={geomRef}>
        <bufferAttribute
          attach="attributes-position"
          count={count}
          array={positions}
          itemSize={3}
        />
      </bufferGeometry>
      <pointsMaterial
        size={size}
        color={color}
        map={texture || undefined}
        transparent
        opacity={Math.max(0.75, Math.min(1, opacity))}
        sizeAttenuation={true}
        depthWrite={false}
      />
    </points>
  )
}

/** Sweeping volumetric audit laser scanning the coordinate space */
export function LaserAuditScanner({ active, color }: { active: boolean; color: THREE.Color }) {
  const meshRef = useRef<THREE.Mesh>(null)

  useFrame(({ clock }) => {
    if (!meshRef.current) return
    const t = clock.getElapsedTime()
    meshRef.current.position.y = Math.sin(t * 1.5) * 2.2
  })

  if (!active) return null

  return (
    <mesh ref={meshRef} rotation={[-Math.PI / 2, 0, 0]}>
      <planeGeometry args={[10, 10]} />
      <meshBasicMaterial
        color={color}
        transparent
        opacity={0.09}
        side={THREE.DoubleSide}
        depthWrite={false}
      />
    </mesh>
  )
}

/** 3D Adversarial Canary Probes with Solid Core, Vertical Drop Stem, and Concentric Radar Pulses */
export function CanaryProbes({
  points,
  color,
  visible,
  offsetX = 0,
  onClick,
}: {
  points: Point3[]
  color: THREE.Color
  visible: boolean
  offsetX?: number
  onClick?: () => void
}) {
  const groupRef = useRef<THREE.Group>(null)

  useFrame(({ clock }) => {
    if (!groupRef.current) return
    const t = clock.getElapsedTime()
    const pulseScale = 1 + Math.sin(t * 4.0) * 0.35
    groupRef.current.children.forEach((child) => {
      const ring = child.getObjectByName('radarRing')
      if (ring) {
        ring.scale.set(pulseScale, pulseScale, pulseScale)
      }
    })
  })

  if (!visible || !points.length) return null

  return (
    <group ref={groupRef}>
      {points.slice(0, 50).map((p, idx) => {
        const x = p[0] + offsetX
        const y = p[1]
        const z = p[2]
        return (
          <group
            key={idx}
            position={[x, y, z]}
            onClick={(e) => {
              e.stopPropagation()
              onClick?.()
            }}
          >
            {/* Solid glowing central core sphere */}
            <mesh>
              <sphereGeometry args={[0.095, 16, 16]} />
              <meshBasicMaterial color={color} />
            </mesh>

            {/* Glowing outer halo */}
            <mesh>
              <sphereGeometry args={[0.13, 16, 16]} />
              <meshBasicMaterial color={color} transparent opacity={0.3} depthWrite={false} />
            </mesh>

            {/* Concentric pulsing radar sonar ring */}
            <mesh name="radarRing" rotation={[-Math.PI / 2, 0, 0]}>
              <ringGeometry args={[0.16, 0.22, 32]} />
              <meshBasicMaterial
                color={color}
                side={THREE.DoubleSide}
                transparent
                opacity={0.75}
                depthWrite={false}
              />
            </mesh>

            {/* Vertical laser drop line down to the chamber floor */}
            <lineSegments>
              <bufferGeometry>
                <bufferAttribute
                  attach="attributes-position"
                  count={2}
                  array={new Float32Array([0, 0, 0, 0, -2.4 - y, 0])}
                  itemSize={3}
                />
              </bufferGeometry>
              <lineBasicMaterial color={color} transparent opacity={0.35} linewidth={1} />
            </lineSegments>

            {/* Floor landing reticle */}
            <mesh position={[0, -2.39 - y, 0]} rotation={[-Math.PI / 2, 0, 0]}>
              <ringGeometry args={[0.08, 0.12, 16]} />
              <meshBasicMaterial color={color} transparent opacity={0.4} side={THREE.DoubleSide} />
            </mesh>
          </group>
        )
      })}
    </group>
  )
}

/** Nearest-neighbor attack affinity lines connecting each canary to its nearest synthetic record */
export function NearestMatchLinks({
  cloud,
  visible,
  color,
  offsetXCanary = 0,
  offsetXSynth = 0,
}: {
  cloud: Cloud | null
  visible: boolean
  color: string
  offsetXCanary?: number
  offsetXSynth?: number
}) {
  const geometry = useMemo(() => {
    const g = new THREE.BufferGeometry()
    if (!cloud?.canaries.length || !cloud.synthetic.length) return g

    const positions: number[] = []
    const canaries = cloud.canaries.slice(0, 50)
    for (const c of canaries) {
      let best = Infinity
      let closest: Point3 = cloud.synthetic[0]
      for (const s of cloud.synthetic) {
        const d = (c[0] - s[0]) ** 2 + (c[1] - s[1]) ** 2 + (c[2] - s[2]) ** 2
        if (d < best) {
          best = d
          closest = s
        }
      }
      positions.push(
        c[0] + offsetXCanary,
        c[1],
        c[2],
        closest[0] + offsetXSynth,
        closest[1],
        closest[2],
      )
    }

    g.setAttribute('position', new THREE.Float32BufferAttribute(positions, 3))
    return g
  }, [cloud, offsetXCanary, offsetXSynth])

  if (!visible || !cloud?.canaries.length || !cloud.synthetic.length) return null

  return (
    <lineSegments geometry={geometry}>
      <lineBasicMaterial color={color} transparent opacity={0.65} linewidth={1.5} />
    </lineSegments>
  )
}

/** Side-by-Side Split Divider Hologram */
export function SplitDividerPlane({ visible }: { visible: boolean }) {
  if (!visible) return null

  return (
    <group position={[0, 0, 0]}>
      {/* Translucent partition plane */}
      <mesh rotation={[0, Math.PI / 2, 0]}>
        <planeGeometry args={[10, 5]} />
        <meshBasicMaterial
          color="#38BDF8"
          transparent
          opacity={0.06}
          side={THREE.DoubleSide}
          depthWrite={false}
        />
      </mesh>
      {/* Central glowing vertical laser divider */}
      <lineSegments>
        <bufferGeometry>
          <bufferAttribute
            attach="attributes-position"
            count={2}
            array={new Float32Array([0, -2.4, -4, 0, 2.5, -4])}
            itemSize={3}
          />
        </bufferGeometry>
        <lineBasicMaterial color="#38BDF8" transparent opacity={0.6} />
      </lineSegments>
    </group>
  )
}

/** Engineered coordinate stage bounding box & measurement axes */
export function MeasurementBoundingBox({ gridSubColor }: { gridSubColor: string }) {
  return (
    <group>
      {/* Floor Grid */}
      <group position={[0, -2.4, 0]}>
        <gridHelper args={[14, 28, '#8A5A2B', gridSubColor]} />
      </group>
      {/* Measurement Cage */}
      <lineSegments>
        <edgesGeometry args={[new THREE.BoxGeometry(12, 4.8, 8)]} />
        <lineBasicMaterial color="#8A5A2B" transparent opacity={0.16} />
      </lineSegments>
    </group>
  )
}

export function CameraRig({ view, orbitActive }: { view: CameraView; orbitActive: boolean }) {
  const { camera } = useThree()

  useEffect(() => {
    if (view === 'top') {
      camera.position.set(0, 11, 0)
      camera.lookAt(0, 0, 0)
    } else if (view === 'side') {
      camera.position.set(11, 0, 0)
      camera.lookAt(0, 0, 0)
    } else if (view === 'cinematic') {
      camera.position.set(6.5, 3.2, 7.5)
      camera.lookAt(0, 0, 0)
    } else {
      camera.position.set(5.2, 3.4, 6.2)
      camera.lookAt(0, 0, 0)
    }
  }, [view, camera])

  return (
    <OrbitControls
      minDistance={2}
      maxDistance={22}
      autoRotate={orbitActive || view === 'cinematic'}
      autoRotateSpeed={view === 'cinematic' ? 0.75 : 0.3}
      enableDamping
      dampingFactor={0.05}
    />
  )
}
