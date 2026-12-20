"""Pure coordinate conventions shared by particle parsing, simulation and preview.

Game world inside the simulator is right-handed with +Y up and +Z forward.
Blender is (x, -z, y): game +Z becomes Blender -Y, while game +Y becomes
Blender +Z.  Particle asset vectors use (x, y, z) -> game (z, y, -x);
see the CWTools particle simulator assetVectorToWorld/rotateYawVector and
the Stellaris 4.6 BoxEmitter/CVariedValue call chain.
"""
import math


def asset_to_world(vector):
    """Map a particle asset-space vector to simulation/game world coordinates."""
    x, y, z = vector
    return (z, y, -x)

def rotate_about_world_y_deg(vector, yaw_deg):
    """Right-handed rotation about engine world +Y (used by force.yaw)."""
    if not yaw_deg:
        return tuple(vector)
    angle = math.radians(yaw_deg)
    c, s = math.cos(angle), math.sin(angle)
    x, y, z = vector
    return (x * c + z * s, y, -x * s + z * c)

def force_to_world(position, direction, yaw_deg=0.0):
    """Convert force.position and force.direction to simulated world, then apply yaw."""
    p = asset_to_world(position); d = asset_to_world(direction)
    if yaw_deg:
        p = rotate_about_world_y_deg(p, yaw_deg); d = rotate_about_world_y_deg(d, yaw_deg)
    return p, d

def orient_particle_basis(right, up, pitch_rad, yaw_rad):
    """Rotate Blender-space quad basis vectors by accumulated engine pitch/yaw increments.

    engine pitch is about +X -> Blender +X. engine yaw is about +Y ->
    Blender +Z under game_to_blender(x,-z,y).  Applying yaw around Blender
    +Y was the old bug.  Returned tuples are pure floats for host tests.
    """
    if pitch_rad != 0.0:
        cp, sp = math.cos(pitch_rad), math.sin(pitch_rad)
        right = (right[0], right[1] * cp - right[2] * sp, right[1] * sp + right[2] * cp)
        up = (up[0], up[1] * cp - up[2] * sp, up[1] * sp + up[2] * cp)
    if yaw_rad != 0.0:
        cy, sy = math.cos(yaw_rad), math.sin(yaw_rad)
        right = (right[0] * cy - right[1] * sy, right[0] * sy + right[1] * cy, right[2])
        up = (up[0] * cy - up[1] * sy, up[0] * sy + up[1] * cy, up[2])
    return right, up

def orient_particle_basis_arrays(right, up, pitch_rad, yaw_rad):
    """Vectorized numpy form of orient_particle_basis; inputs are (n,3) arrays."""
    import numpy as np
    cp, sp = np.cos(pitch_rad)[:, None], np.sin(pitch_rad)[:, None]
    cy, sy = np.cos(yaw_rad)[:, None], np.sin(yaw_rad)[:, None]
    R = np.broadcast_to(right, (len(pitch_rad), 3)).astype(float, copy=True)
    U = np.broadcast_to(up, (len(pitch_rad), 3)).astype(float, copy=True)
    rx0 = R[:, 0].copy(); rx1 = R[:, 1] * cp[:, 0] - R[:, 2] * sp[:, 0]; rx2 = R[:, 1] * sp[:, 0] + R[:, 2] * cp[:, 0]
    ux0 = U[:, 0].copy(); ux1 = U[:, 1] * cp[:, 0] - U[:, 2] * sp[:, 0]; ux2 = U[:, 1] * sp[:, 0] + U[:, 2] * cp[:, 0]
    R = np.stack([rx0 * cy[:, 0] - rx1 * sy[:, 0], rx0 * sy[:, 0] + rx1 * cy[:, 0], rx2], axis=1)
    U = np.stack([ux0 * cy[:, 0] - ux1 * sy[:, 0], ux0 * sy[:, 0] + ux1 * cy[:, 0], ux2], axis=1)
    return R, U
