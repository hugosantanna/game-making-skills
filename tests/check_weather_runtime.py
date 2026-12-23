"""Exercise the local offline preview and wet materials with a supplied Three.js classic bundle."""
import argparse
from pathlib import Path
from playwright.sync_api import sync_playwright

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("output", type=Path)
parser.add_argument("three", type=Path)
parser.add_argument("--chrome")
args = parser.parse_args()
with sync_playwright() as p:
    browser = p.chromium.launch(executable_path=args.chrome, args=["--enable-unsafe-swiftshader"])
    page = browser.new_page(offline=True)
    errors = []
    page.on("pageerror", lambda err: errors.append(str(err)))
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.goto((args.output / "index.html").resolve().as_uri())
    page.wait_for_selector("input:enabled", timeout=8000)
    page.evaluate("""() => { window.seek = s => {
      const slider = document.querySelector('input');
      slider.value=s;slider.dispatchEvent(new Event('input'));
      return document.querySelector('canvas').toDataURL();
    }}""")
    dry = page.evaluate("seek(0)")
    wet = page.evaluate("seek(15)")
    assert dry != wet and dry == page.evaluate("seek(0)")
    page.get_by_role("button", name="Play").click()
    page.wait_for_function("Number(document.querySelector('input').value) > 0")
    page.evaluate("seek(0)")
    page.add_script_tag(path=str(args.three))
    page.add_script_tag(path=str(args.output / "three-weather.js"))
    result = page.evaluate("""() => {
      const T=THREE, renderer=new T.WebGLRenderer(), scene=new T.Scene();
      const camera=new T.OrthographicCamera(-1,1,1,-1,.01,10);
      camera.position.z=2;
      renderer.setSize(32,32);
      scene.add(new T.AmbientLight(0xffffff,2));
      const driver=createWeatherDriver(T,frames);
      const mask=new T.DataTexture(new Uint8Array([255,255,255,255,0,0,255,255]),2,1);
      mask.needsUpdate=true;
      const base=new T.MeshStandardMaterial({color:0xb0a080});
      const plane=new T.Mesh(new T.PlaneGeometry(2,2),base);
      scene.add(plane);
      const gl=renderer.getContext();
      function pixel(x) {
        const buf=new Uint8Array(4);
        gl.readPixels(x,16,1,1,gl.RGBA,gl.UNSIGNED_BYTE,buf);
        return buf[0]
      }
      function sample(s) {
        driver.update(s);
        renderer.render(scene,camera);
        return [pixel(8),pixel(24)]
      }
      return [null,mask].map(access=>{
        plane.material=driver.material(base,mask,access);
        return [sample(0),sample(15),sample(0)]
      })
    }""")
    assert not errors, errors
    for initial, peak, replay in result:
        assert initial == replay and peak[0] < initial[0] and peak[1] == initial[1], result
    browser.close()
    print("Preview playback, replay, wall and paving pixels passed", result)
