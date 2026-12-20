"""Host tests for particle coordinate contracts corrected from engine/CWTools evidence."""
from __future__ import annotations
import math, sys, types, unittest
from pathlib import Path

# pdx_particles/__init__.py imports Blender UI modules. Load only its bpy-free
# parser/simulator/coordinates through a package stub on ordinary Python hosts.
_pkg = types.ModuleType("pdx_particles")
_pkg.__path__ = [str(Path(__file__).resolve().parents[1] / "pdx_particles")]
sys.modules.setdefault("pdx_particles", _pkg)
from pdx_particles import parser as P
from pdx_particles import simulator as S
from pdx_particles.coordinates import asset_to_world, force_to_world, orient_particle_basis, orient_particle_basis_arrays, rotate_about_world_y_deg

def close(a, b, tol=1e-9): return max(abs(x-y) for x,y in zip(a,b)) <= tol

class ParticleCoordinateTests(unittest.TestCase):
    def test_asset_vectors_map_to_y_up_world_and_force_yaw_rotates_position_and_direction(self):
        self.assertEqual(asset_to_world((1, 2, 3)), (3, 2, -1))
        # CWTools assetVectorToWorld: asset +X points world -Z.
        self.assertEqual(asset_to_world((1, 0, 0)), (0, 0, -1))
        p, d = force_to_world((0, 0, 2), (1, 0, 0), 90)
        self.assertTrue(close(p, (0, 0, -2))); self.assertTrue(close(d, (-1, 0, 0)))
        self.assertTrue(close(rotate_about_world_y_deg((1, 0, 0), 90), (0, 0, -1)))
        # Parsing performs both conversion and yaw once; simulator must not repeat it.
        src = 'particle = { name="force_probe" force = { name="push" type=planar direction={ 1 0 0 } position={ 0 0 2 } yaw=90 amount=1 } }'
        system = P.PdxParticleSystem(P.parse_text(src)[0], None); f = system.forces["push"]
        self.assertTrue(close(f.position, (0, 0, -2))); self.assertTrue(close(f.direction, (-1, 0, 0)))
        # CWTools planar-force regression: asset direction +X with yaw 90 accelerates world -X.
        self.assertTrue(close(f.direction, (-1.0, 0.0, 0.0)))
    def test_parsed_force_accelerates_in_world_coordinates_for_scalar_and_vector_paths(self):
        src = 'particle = { name="force_probe" force = { name="push" type=planar direction={ 1 0 0 } position={ 0 0 2 } amount=10 } subsystem = { name="spark" max_amount=4 emitter_type=point emission={ 80 0 } life={ 1 0 } velocity={ 0 0 } size={ 1 0 } force="push" } }'
        system = P.PdxParticleSystem(P.parse_text(src)[0], None); force = system.forces["push"]
        self.assertEqual(force.direction, (0.0, 0.0, -1.0)); self.assertEqual(force.position, (2.0, 0.0, 0.0))
        st = S.SystemSim(system).subs[0]; st.spawn_count = 0; st._spawn(0.0)
        ax, ay, az = st._accel(st.particles[0][2:5], (0.0, 0.0, 0.0), 0.0)
        self.assertAlmostEqual(ax, 0.0); self.assertAlmostEqual(ay, 0.0); self.assertAlmostEqual(az, -10.0)
        if S._NP is not None:
            import numpy as np
            vax, vay, vaz = S._accel_vec(np.array([0.0]), np.array([0.0]), np.array([0.0]), st.forces, 0.0)
            self.assertAlmostEqual(float(vaz[0]), -10.0)
    def test_box_emitter_x_scatters_world_z_and_z_scatters_world_x_with_variance(self):
        src = 'particle = { name="box_probe" subsystem = { name="box" emitter_type=box max_amount=400 box_emitter_x={ 2 0 } box_emitter_y={ 0.5 0 } box_emitter_z={ 4 0 } life={ 1 0 } emission={ 100 0 } } }'
        system = P.PdxParticleSystem(P.parse_text(src)[0], None); st = S.SystemSim(system).subs[0]
        for i in range(200): st.spawn_count = i; st._spawn(0.0)
        xs = [p[2] for p in st.particles]; ys = [p[3] for p in st.particles]; zs = [p[4] for p in st.particles]
        # CWTools initialPosition: boxEmitterX -> world Z, Y -> world Y, Z -> world X.
        self.assertLessEqual(max(abs(v) for v in xs), 4.0 + 1e-9); self.assertGreater(max(abs(v) for v in xs), 3.9)
        self.assertLessEqual(max(abs(v) for v in ys), 0.5 + 1e-9); self.assertGreater(max(abs(v) for v in ys), 0.48)
        self.assertLessEqual(max(abs(v) for v in zs), 2.0 + 1e-9); self.assertGreater(max(abs(v) for v in zs), 1.95)
        self.assertTrue(min(xs) < -3.0 and max(xs) > 3.0 and min(zs) < -1.5 and max(zs) > 1.5, "box samples must be symmetric around zero")
    def test_yaw_increment_rotates_about_blender_z_not_blender_y(self):
        r0 = (1.0, 0.0, 0.0); u0 = (0.0, 0.0, 1.0)
        r, u = orient_particle_basis(r0, u0, 0.0, math.pi / 2.0)
        self.assertTrue(close(r, (0.0, 1.0, 0.0), 1e-12)); self.assertTrue(close(u, (0.0, 0.0, 1.0), 1e-12))
        # Reject the old Ry implementation: it sent right +X to Blender -Z.
        self.assertGreater(r[1], 0.999)
        rp, up = orient_particle_basis(r0, u0, math.pi / 2.0, 0.0)
        self.assertTrue(close(rp, (1.0, 0.0, 0.0), 1e-12)); self.assertTrue(close(up, (0.0, -1.0, 0.0), 1e-12))
    def test_vectorized_orientation_matches_scalar_formula_for_varied_increments(self):
        import numpy as np
        for right, up in [((1.0,0.0,0.0),(0.0,0.0,1.0)), ((0.0,0.0,-1.0),(0.0,1.0,0.0))]:
            pa = np.array([0.0, 0.3, -1.2, math.pi/2]); ya = np.array([math.pi/2, -0.7, 2.0, 0.0])
            R, U = orient_particle_basis_arrays(right, up, pa, ya)
            for i in range(len(pa)):
                r0, u0 = orient_particle_basis(right, up, float(pa[i]), float(ya[i]))
                self.assertTrue(close(tuple(R[i]), r0, 1e-12)); self.assertTrue(close(tuple(U[i]), u0, 1e-12))
    def test_roll_is_a_normal_axis_spin_not_a_world_axis_twist_and_stays_in_snapshot_angle(self):
        src = 'particle = { name="roll_probe" subsystem = { name="spark" max_amount=1 emitter_type=point emission={ 60 0 } velocity={ 0 0 } life={ 2 0 } size={ 1 0 } rotation_speed={ 0 0 } rotation_speed_roll={ 30 0 } } }'
        system = P.PdxParticleSystem(P.parse_text(src)[0], None); st = S.SystemSim(system).subs[0]
        st.spawn_count = 0; st._spawn(0.0); st.t = 1.0
        row = st.snapshot()[0]; self.assertAlmostEqual(row[8], math.radians(30.0), places=12); self.assertEqual(row[10:12], (0.0, 0.0))
        self.assertEqual(st.pitch_speed, 0.0); self.assertEqual(st.yaw_speed, 0.0)

if __name__ == "__main__": unittest.main(verbosity=2)
