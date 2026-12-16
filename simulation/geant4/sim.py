"""Geant4 gamma transport: energy deposited in the CsI(Tl) cube for a source in the dark box.

    uv run python simulation/geant4/sim.py salt 2000000      # K-40 gammas from the KCl salt tub
    uv run python simulation/geant4/sim.py disc 1000000      # Cs-137 gammas from a check disc on the source carriage

Writes simulation/geant4/out/<setup>.npz: the energy deposited in the crystal for every event that left any
(keV), the number of primaries, and what one primary stands for. analyze.py turns that into spectra and rates.

Gammas only: each primary is one gamma, isotropic, from a point drawn uniformly in the source volume. K-40's beta
(and its bremsstrahlung in the salt) is left out, as is light transport in the crystal; the detector's resolution
is applied afterwards. Geometry is in the box frame of mechanical/dark_box (mm): x from the feedthrough wall's
inside face, y across, z up from the inside floor; dimensions come from layout.py and make_parts.py.

Geant4 data: only the electromagnetic data sets are needed (G4EMLOW, G4ENSDFSTATE, PhotonEvaporation,
G4PARTICLEXS), in ~/.geant4_pybind. The other data sets are marked as not used so the package doesn't ask for them.
"""
import os
import sys
import time
from pathlib import Path

import numpy as np

DATA = Path.home() / ".geant4_pybind"
os.environ.setdefault("G4LEDATA", str(DATA / "G4EMLOW9.0"))
os.environ.setdefault("G4ENSDFSTATEDATA", str(DATA / "G4ENSDFSTATE3.0"))
os.environ.setdefault("G4LEVELGAMMADATA", str(DATA / "PhotonEvaporation6.1.2"))
os.environ.setdefault("G4PARTICLEXSDATA", str(DATA / "G4PARTICLEXS4.2"))
for v in ("G4NEUTRONHPDATA", "G4RADIOACTIVEDATA", "G4PIIDATA", "G4REALSURFACEDATA", "G4SAIDXSDATA", "G4ABLADATA",
          "G4INCLDATA", "G4CHANNELINGDATA"):
    os.environ.setdefault(v, str(DATA / "not-used"))

import geant4_pybind as g4  # noqa: E402

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent.parent / "mechanical" / "dark_box"))
import layout as L  # noqa: E402

mm, keV, g, cm3 = g4.mm, g4.keV, g4.g, g4.cm3

# ---------------- dimensions (box frame, mm) ----------------
INSIDE = (0, L.IN_L, 0, L.IN_W, 0, L.IN_D)               # 214.5 x 138.5 x 49.5
OUTSIDE = (-4.0, L.IN_L + 4.0, -4.0, L.IN_W + 4.0, -3.0, L.IN_D + 3.0)   # cast walls ~4, floor and lid ~3
CRYSTAL = (L.X_SIPM, L.X_SIPM + L.CUBE, L.Y_AX - L.CUBE / 2, L.Y_AX + L.CUBE / 2, L.Z_AX - L.CUBE / 2, L.Z_AX + L.CUBE / 2)
PLATE = (1.5, 213.0, 0.6, 137.9, 0.0, L.PLATE_T)          # base plate
RAIL = (L.RAIL_X[0], L.RAIL_X[1], L.Y_AX - L.RAIL_W / 2, L.Y_AX + L.RAIL_W / 2, L.PLATE_T, L.PLATE_T + L.RAIL_H)
COLLAR_ROOF = (CRYSTAL[1] + 0.6, 121.5, L.Y_AX - 12.5, L.Y_AX + 12.5, L.Z_AX - 12.5, L.Z_AX + 12.5)   # 1.2 mm in front

# salt tub (make_parts.py): walls 2 mm, notched at the far end; channel over the rail with a hump inside
TUB_A = (124.0, 190.5, 5.0, 133.5, L.PLATE_T, 39.5)
TUB_B = (190.5, 207.0, 20.5, 124.5, L.PLATE_T, 39.5)
TUB_LID = (124.0, 207.0, 5.0, 133.5, 39.5, 41.5)
SALT_A = (126.0, 190.5, 7.0, 131.5, L.PLATE_T + 2.0, 37.5)
SALT_B = (190.5, 205.0, 22.5, 122.5, L.PLATE_T + 2.0, 37.5)
CH = L.RAIL_W / 2 + 0.3
HUMP = (L.Y_AX - CH - 2.0, L.Y_AX + CH + 2.0, L.PLATE_T + L.RAIL_H + 0.4 + 2.0)   # PETG over the channel, y0, y1, top z
WORLD_C = np.array([107.25, 69.25, 25.0])   # box-frame point at the Geant4 world origin
KCL_DENSITY = 1.1     # g/cm3, granular salt substitute poured loose (assumption: weigh a known volume of yours)

# check disc on the source carriage: point source at the disc's centre, SRC_GAP from the crystal face
DISC_SRC = (L.SRC_X + L.SRC_T / 2, L.Y_AX, L.Z_AX)


def salt_volume_cm3():
    def v(b):
        return (b[1] - b[0]) * (b[3] - b[2]) * (b[5] - b[4])
    hump = (SALT_B[1] - SALT_A[0]) * (HUMP[1] - HUMP[0]) * (HUMP[2] - SALT_A[4])
    return (v(SALT_A) + v(SALT_B) - hump) / 1000


def in_salt(p):
    x, y, z = p[:, 0], p[:, 1], p[:, 2]
    a = (x >= SALT_A[0]) & (x < SALT_A[1]) & (y >= SALT_A[2]) & (y <= SALT_A[3])
    b = (x >= SALT_B[0]) & (x <= SALT_B[1]) & (y >= SALT_B[2]) & (y <= SALT_B[3])
    hump = (y > HUMP[0]) & (y < HUMP[1]) & (z < HUMP[2])
    return (a | b) & ~hump & (z >= SALT_A[4]) & (z <= SALT_A[5])


def salt_points(n, rng):
    out = []
    while sum(len(o) for o in out) < n:
        p = rng.uniform([SALT_A[0], SALT_A[2], SALT_A[4]], [SALT_B[1], SALT_A[3], SALT_A[5]], (2 * n, 3))
        out.append(p[in_salt(p)])
    return np.concatenate(out)[:n]


# ---------------- Geant4 ----------------
def materials():
    nist = g4.G4NistManager.Instance()
    el = {s: nist.FindOrBuildElement(s) for s in ("H", "C", "O", "K", "Cl")}
    petg = g4.G4Material("PETG", 1.27 * g / cm3, 3)       # polyethylene terephthalate glycol, ~C10H8O4
    petg.AddElement(el["C"], 10)
    petg.AddElement(el["H"], 8)
    petg.AddElement(el["O"], 4)
    kcl = g4.G4Material("KCl_bulk", KCL_DENSITY * g / cm3, 2)
    kcl.AddElement(el["K"], 1)
    kcl.AddElement(el["Cl"], 1)
    return dict(air=nist.FindOrBuildMaterial("G4_AIR"), al=nist.FindOrBuildMaterial("G4_Al"),
                csi=nist.FindOrBuildMaterial("G4_CESIUM_IODIDE"), petg=petg, kcl=kcl)


class Detector(g4.G4VUserDetectorConstruction):
    def __init__(self, setup):
        super().__init__()
        self.setup = setup
        self.keep = []

    def box(self, name, mat, b, mother, mother_c):
        """Box b = (x0, x1, y0, y1, z0, z1) in the box frame, placed in mother (whose centre is mother_c)."""
        half = [(b[1] - b[0]) / 2, (b[3] - b[2]) / 2, (b[5] - b[4]) / 2]
        c = np.array([(b[0] + b[1]) / 2, (b[2] + b[3]) / 2, (b[4] + b[5]) / 2])
        s = g4.G4Box(name, half[0] * mm, half[1] * mm, half[2] * mm)
        lv = g4.G4LogicalVolume(s, mat, name)
        d = c - mother_c
        pv = g4.G4PVPlacement(None, g4.G4ThreeVector(d[0] * mm, d[1] * mm, d[2] * mm), lv, name, mother, False, 0, True)
        self.keep += [s, lv, pv]
        return lv, c

    def Construct(self):
        M = self.M = materials()
        wc = WORLD_C
        ws = g4.G4Box("world", 200 * mm, 150 * mm, 100 * mm)
        wlv = g4.G4LogicalVolume(ws, M["air"], "world")
        wpv = g4.G4PVPlacement(None, g4.G4ThreeVector(), wlv, "world", None, False, 0)
        self.keep += [ws, wlv, wpv]
        shell, sc = self.box("box_shell", M["al"], OUTSIDE, wlv, wc)
        inside, ic = self.box("box_inside", M["air"], INSIDE, shell, sc)
        self.box("base_plate", M["petg"], PLATE, inside, ic)
        self.box("rail", M["petg"], RAIL, inside, ic)
        self.box("collar_roof", M["petg"], COLLAR_ROOF, inside, ic)
        self.crystal_lv, _ = self.box("crystal", M["csi"], CRYSTAL, inside, ic)
        if self.setup == "salt":
            ta, tac = self.box("tub_a", M["petg"], TUB_A, inside, ic)
            tb, tbc = self.box("tub_b", M["petg"], TUB_B, inside, ic)
            self.box("tub_lid", M["petg"], TUB_LID, inside, ic)
            for name, (mlv, mc), s in (("salt_a", (ta, tac), SALT_A), ("salt_b", (tb, tbc), SALT_B)):
                slv, scc = self.box(name, M["kcl"], s, mlv, mc)
                self.box(name + "_hump", M["petg"], (s[0], s[1], HUMP[0], HUMP[1], s[4], HUMP[2]), slv, scc)
            for name, (mlv, mc), s in (("chan_a", (ta, tac), TUB_A), ("chan_b", (tb, tbc), TUB_B)):
                self.box(name, M["air"], (s[0], s[1], L.Y_AX - CH, L.Y_AX + CH, s[4], s[4] + L.RAIL_H + 0.4), mlv, mc)
        return wpv

    def ConstructSDandField(self):
        self.sd = CrystalSD("crystal_sd")
        g4.G4SDManager.GetSDMpointer().AddNewDetector(self.sd)
        self.SetSensitiveDetector(self.crystal_lv, self.sd)


class CrystalSD(g4.G4VSensitiveDetector):
    def __init__(self, name):
        super().__init__(name)
        self.edep = 0.0

    def ProcessHits(self, step, history):
        self.edep += step.GetTotalEnergyDeposit()
        return True


class Gun(g4.G4VUserPrimaryGeneratorAction):
    def __init__(self, setup, n, seed=1):
        super().__init__()
        self.gun = g4.G4ParticleGun(1)
        self.gun.SetParticleDefinition(g4.G4Gamma.Definition())
        self.gun.SetParticleEnergy((1460.8 if setup == "salt" else 661.657) * keV)
        rng = np.random.default_rng(seed)
        self.pos = salt_points(n, rng) if setup == "salt" else np.tile(DISC_SRC, (n, 1))
        u = rng.normal(size=(n, 3))
        self.dir = u / np.linalg.norm(u, axis=1)[:, None]
        self.i = 0

    def GeneratePrimaries(self, event):
        p, d = self.pos[self.i] - WORLD_C, self.dir[self.i]
        self.i += 1
        self.gun.SetParticlePosition(g4.G4ThreeVector(p[0] * mm, p[1] * mm, p[2] * mm))
        self.gun.SetParticleMomentumDirection(g4.G4ThreeVector(*d))
        self.gun.GeneratePrimaryVertex(event)


class Events(g4.G4UserEventAction):
    def __init__(self, det):
        super().__init__()
        self.det, self.out = det, []

    def BeginOfEventAction(self, event):
        self.det.sd.edep = 0.0

    def EndOfEventAction(self, event):
        if self.det.sd.edep > 0:
            self.out.append(self.det.sd.edep / keV)


class Actions(g4.G4VUserActionInitialization):
    def __init__(self, det, setup, n):
        super().__init__()
        self.det, self.setup, self.n = det, setup, n

    def Build(self):
        self.gun = Gun(self.setup, self.n)
        self.ev = Events(self.det)
        self.SetUserAction(self.gun)
        self.SetUserAction(self.ev)


def main(setup, n):
    rm = g4.G4RunManagerFactory.CreateRunManager(g4.G4RunManagerType.Serial)
    det = Detector(setup)
    rm.SetUserInitialization(det)
    phys = g4.G4VModularPhysicsList()
    phys.RegisterPhysics(g4.G4EmStandardPhysics_option4())
    rm.SetUserInitialization(phys)
    act = Actions(det, setup, n)
    rm.SetUserInitialization(act)
    ui = g4.G4UImanager.GetUIpointer()
    for c in ("/control/verbose 0", "/run/verbose 0", "/event/verbose 0", "/tracking/verbose 0"):
        ui.ApplyCommand(c)
    ui.ApplyCommand("/process/em/verbose 0")
    ui.ApplyCommand("/process/had/verbose 0")
    rm.Initialize()
    t = time.time()
    rm.BeamOn(n)
    e = np.array(act.ev.out)
    (HERE / "out").mkdir(exist_ok=True)
    meta = dict(setup=setup, n=n, gamma_kev=1460.8 if setup == "salt" else 661.657, seconds=time.time() - t)
    if setup == "salt":
        meta.update(salt_cm3=salt_volume_cm3(), kcl_density=KCL_DENSITY)
    np.savez(HERE / "out" / f"{setup}.npz", edep=e, **meta)
    print(f"{setup}: {n} gammas, {len(e)} deposited energy in the crystal, {meta['seconds']:.0f} s")


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 100000)
