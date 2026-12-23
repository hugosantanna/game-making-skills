// Classic script. Load after sample.js and pass the application's THREE namespace.
// One instance per weather clock. Textures use the same UV0 layout as the meshes.
function createWeatherDriver(THREE, frames) {
  const rain = {value:0}, wind = {value:0}, pool = {value:0};
  const wall = {value:0}, ground = {value:0}, cloud = {value:0};
  function material(original, mask, access=null) {
    if (!original.isMeshStandardMaterial || !mask?.isTexture || (access && !access.isTexture))
      throw new TypeError("Expected a Standard material and data textures");
    const road = !!access;
    const m = original.clone();
    m.customProgramCacheKey = () => road ? 'weather-road-v1' : 'weather-wall-v1';
    m.onBeforeCompile = shader => {
      if (!shader.fragmentShader.includes('#include <roughnessmap_fragment>'))
        throw new Error('Check this Three.js version for a roughness chunk');
      Object.assign(shader.uniforms, {wxMask:{value:mask},wxAccess:{value:access},
        wxWet:road?ground:wall,wxPool:pool});
      shader.vertexShader = 'varying vec2 wxUV;\n' + shader.vertexShader.replace(
        '#include <begin_vertex>', '#include <begin_vertex>\nwxUV=uv;');
      const response = road
        ? 'vec2 wet=vec2(wxWet*packedWx.g,wxPool*packedWx.b)*texture2D(wxAccess,wxUV).r;'
        : 'vec2 wet=vec2(wxWet*packedWx.r*packedWx.b,0.0);';
      shader.fragmentShader = 'varying vec2 wxUV; uniform sampler2D wxMask,wxAccess; uniform float wxWet,wxPool;\n'
        + shader.fragmentShader.replace('#include <roughnessmap_fragment>',
          '#include <roughnessmap_fragment>\nvec4 packedWx=texture2D(wxMask,wxUV);\n'+response+
          '\n diffuseColor.rgb*=1.0-0.28*wet.x; roughnessFactor=mix(roughnessFactor,0.12,clamp(0.68*wet.x+wet.y,0.0,1.0));');
    };
    return m;
  }
  function update(seconds) {
    const f = sampleWeather(frames, seconds);
    rain.value=f.rain; wind.value=f.wind; cloud.value=f.cloud;
    wall.value=f.wall; ground.value=f.ground; pool.value=f.pool;
    return f;
  }
  return {material,update,rain,wind,cloud,wall,ground,pool};
}
