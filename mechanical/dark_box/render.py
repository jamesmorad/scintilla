"""Offscreen renders of the dark box set-ups: uv run python mechanical/dark_box/render.py"""
from pathlib import Path
import vtk

HERE = Path(__file__).parent
STL = HERE / "stl"
IN_L, IN_W, IN_D, WALL = 214.5, 138.5, 49.5, 4.0
FEED_Y, FEED_Z = [21.25, 43.25, 65.25, 87.25, 109.25], 22.0
PRINT, BOARD, XTAL = (0.45, 0.80, 0.70), (0.12, 0.36, 0.18), (0.80, 0.85, 0.98)
SETS = {
    "gamma": ["base_plate", "breakout_frame", "crystal_collar", "source_carriage",
              "_ref_breakout", "_ref_module", "_ref_crystal"],
    "calibration": ["base_plate", "breakout_frame", "led_carriage", "pinhole_slider",
                    "_ref_breakout", "_ref_module", "_ref_led_board"],
}


def actor_from(src, color, opacity=1.0, edges=False):
    m = vtk.vtkPolyDataMapper(); m.SetInputConnection(src.GetOutputPort())
    a = vtk.vtkActor(); a.SetMapper(m)
    p = a.GetProperty(); p.SetColor(*color); p.SetOpacity(opacity)
    if edges:
        p.SetRepresentationToWireframe(); p.SetLineWidth(1.5)
    return a


def cube(x0, x1, y0, y1, z0, z1):
    c = vtk.vtkCubeSource(); c.SetBounds(x0, x1, y0, y1, z0, z1); return c


def render(name, parts, cam, out):
    r = vtk.vtkRenderer(); r.SetBackground(1, 1, 1)
    for p in parts:
        rd = vtk.vtkSTLReader(); rd.SetFileName(str(STL / f"{p}.stl"))
        col = XTAL if "crystal" in p else BOARD if p.startswith("_ref") else PRINT
        r.AddActor(actor_from(rd, col, 0.55 if ("crystal" in p and "_ref" in p) else 1.0))
    body = STL / "_ref_box_body.stl"
    if body.exists():                         # the real Hammond body, see-through
        rd = vtk.vtkSTLReader(); rd.SetFileName(str(body))
        r.AddActor(actor_from(rd, (0.72, 0.72, 0.74), 0.30))
    else:
        r.AddActor(actor_from(cube(-WALL, IN_L + WALL, -WALL, IN_W + WALL, -3, IN_D), (0.4, 0.4, 0.4), 1, True))
    for y in FEED_Y:                          # bulkhead + adapter stand-ins
        for (x0, x1, d, c) in ((-WALL - 3, 14, 15.5 if y != 43.25 else 12, (0.6, 0.6, 0.62)),
                               (14, 43.5, 14, (0.85, 0.7, 0.3))):
            if y == 43.25 and x0 > 0:
                continue
            cy = vtk.vtkCylinderSource(); cy.SetRadius(d / 2); cy.SetHeight(x1 - x0); cy.SetResolution(32)
            t = vtk.vtkTransform(); t.Translate((x0 + x1) / 2, y, FEED_Z); t.RotateZ(90)
            tf = vtk.vtkTransformPolyDataFilter(); tf.SetInputConnection(cy.GetOutputPort()); tf.SetTransform(t)
            r.AddActor(actor_from(tf, c))
    lt = vtk.vtkLight(); lt.SetLightTypeToCameraLight(); r.AddLight(lt)
    c = r.GetActiveCamera(); c.SetFocalPoint(110, 69, 18); c.SetPosition(*cam); c.SetViewUp(0, 0, 1)
    r.ResetCamera(); c.Zoom(1.35)
    w = vtk.vtkRenderWindow(); w.SetOffScreenRendering(1); w.AddRenderer(r); w.SetSize(1400, 900); w.Render()
    f = vtk.vtkWindowToImageFilter(); f.SetInput(w); f.SetScale(1); f.Update()
    png = vtk.vtkPNGWriter(); png.SetFileName(str(out)); png.SetInputConnection(f.GetOutputPort()); png.Write()


(HERE / "render").mkdir(exist_ok=True)
for name, parts in SETS.items():
    render(name, parts, (260, -150, 230), HERE / "render" / f"{name}_iso.png")
    render(name, parts, (110, 69.3, 400), HERE / "render" / f"{name}_top.png")
print("ok")
