# Three.js 0.188 for film pictures: what one gets wrong from memory

**(T)** = tested in December 2026 with three 0.188.0 in an invisible Chrome, drawn by the processor. **(R)** = only read, in the source of three 0.188, its [migration guide](https://github.com/mrdoob/three.js/wiki/Migration-Guide) or the page named. Sources: [threejs-skills](https://github.com/CloudAI-X/threejs-skills) (MIT, commit 9dd1234), [three.js](https://github.com/mrdoob/three.js) (MIT), [webgpu-claude-skill](https://github.com/dgreenheck/webgpu-claude-skill) (README says MIT, no licence file; written for r183: seven of its file names do not exist in 0.188 (T), so do not copy from it).

1 which renderer - 2 light in real numbers - 3 colour and tone curve - 4 shadows and the light of the sky - 5 environment picture - 6 sharp surfaces in 4K - 7 exact time - 8 WebGPURenderer - 9 splats - 10 renamed and removed

## 1. Which renderer

- `WebGLRenderer` (`three`): for `studio/picture.js`, GLSL, `onBeforeCompile`. `WebGPURenderer` (`three/webgpu`, shader words from `three/tsl`): node materials, calculations on the card, splats, ambient occlusion. `ShaderMaterial` and `onBeforeCompile` do not run there (R).
- `await renderer.init()` before anything else (R). Without a graphics card write `new THREE.WebGPURenderer({ forceWebGL: true })`: it draws through WebGL 2, and `page_look` and `frames` film it on the processor (T).
- Real WebGPU on the processor: `page_look_gpu PAGE.html OUT.png` switches Chrome to its software adapter, checks that it got it, and stops otherwise (T). What `page_look` hands to a WebGPU page is not checked: it could be the graphics card.

## 2. Light in real numbers (T)

| in the program | unit | a white matt wall then shows (as light, 1 = white) |
|---|---|---|
| `DirectionalLight` 1, straight on | lux | .318 = 1 / pi. White needs 3.14 |
| `AmbientLight` 1, `HemisphereLight` 1 | lux | .318 too |
| `scene.environment` of brightness 1 all round | cd/m2 | 1.0. An AmbientLight needs 3.14 to do the same |
| `PointLight`, `power = 1000` | lumen | becomes 79.6 candela, 6.33 at 2 m |
| `SpotLight`, `power = 1000` | lumen | becomes 318 candela **however narrow the cone is**: take candela from the lamp's data sheet |
| `RectAreaLight` 100, 1 x 1 m, 3 m away | cd/m2 | 3.44; throws no shadow; needs `RectAreaLightUniformsLib.init()` once |

- **Put the exposure into the lights, not into `toneMappingExposure`:** `const k = 1 / (1.2 * 2 ** EV)`; sun = `100000 * k`, bulb `power = 800 * k`, sky in cd/m2 `* k`. Raw lux fails twice: `picture.js` cuts every look at 64 before the exposure (T: a grey ball showed 5 instead of 209), and a glint on polished metal becomes NaN in a half float target (T). With EV 15 in the lights the glint is 2,023 and an 80 % grey card .65 (T). Under `NoToneMapping` the exposure does nothing at all (T).
- New in r188: metals also mirror AmbientLight and HemisphereLight (T: .318, formerly black). Beside an environment that light then comes twice (R).
- `scene.environmentIntensity` dims the environment. `material.envMapIntensity` does nothing to it (T).
- `physicallyCorrectLights`, `useLegacyLights`, `outputEncoding`, `sRGBEncoding`, `texture.encoding` are gone. Nothing warns, the line simply does nothing (T).
- `clearcoatRoughness` never goes below .045, and the roughness of the shape is added to it (R, `lights_physical_fragment.glsl.js`): a lacquer on flat-shaded facets looks blurred. `sheen` does nothing without a `sheenColor` other than black (R).

## 3. Colour and tone curve (T)

`new Color(0x808080)` is .216 of light, `setRGB(.5, .5, .5)` is .5. What the curves make of an amount of light (0 to 255 on the screen):

| light | .02 | .18 | .5 | 1 | 4 | 16 |
|---|---|---|---|---|---|---|
| three `AgXToneMapping` | 37 | 128 | 174 | 202 | 239 | 254 |
| three `ACESFilmicToneMapping` | 21 | 127 | 197 | 226 | 250 | 255 |
| Blender 4.5, AgX | 32 | 118 | 170 | 197 | 233 | 255 |
| Blender 4.5, AgX, Medium High Contrast (what `real_light` sets) | 23 | 118 | 178 | 208 | 244 | 255 |

So three's AgX is paler than Blender's, most of all in the dark. For shots that are cut together with Blender's: hand over **pure light** and develop both alike. This gives a half float EXR that Python's `OpenEXR` reads with the right values (T; not tried with `develop` yet):

```js
import { EXRExporter } from 'three/addons/exporters/EXRExporter.js';      // target: WebGLRenderTarget with THREE.FloatType, for example sum[k] in picture.js
const bytes = await new EXRExporter().parse(renderer, target, { type: THREE.HalfFloatType });        // Uint8Array
```

Into a render target three writes light without curve and without sRGB (T). A ShaderMaterial of your own on the canvas needs `#include <tonemapping_fragment>` and `#include <colorspace_fragment>` at its end, otherwise .5 shows as 128 instead of 188 (T).

## 4. Shadows and the light of the sky

- Defaults (T): shadow picture of 512 pixels, only 5 m to each side of the target, no bias. After changing `shadow.camera.left` and so on call `updateProjectionMatrix()` (R). `PCFSoftShadowMap` only warns and becomes `PCFShadowMap` (T).
- **Three's soft edge is equally wide everywhere** (T: 4 mm, whether the thing hangs 0.2 or 2 m above the floor; shadow picture of 4096 pixels for 8 m). In reality it grows with the distance.
- **A bright ring where a ball or a foot touches the floor** ("it floats"): by default the far side of a thing throws the shadow. `shadowSide: THREE.FrontSide` in its material and a small `normalBias` close it (T, below in [soft_light.jpg](soft_light.jpg)).
- The environment throws no shadow at all. **Cure for both: the many looks.** `at(t, look, looks)` gets the number of the look, so the lamps can stand somewhere else each time: `studio/wander.js`, used in [still_life.js](../examples/still_life.js).

```js
import { wander } from 'studio/wander.js';                // colours already times the exposure: sun = light on a surface that faces it, sky and ground = their own brightness
const step = wander(scene, { sunDir: new THREE.Vector3(-1, 1.1, .7), sun, sky, ground, half: 3 });      // half: metres round `at` that get shadows
picture({ renderer, scene, camera, at: (t, look, looks) => { step(look, looks); /* what moves, from t alone */ } });
```

Checked against formulas (T, `kit.py test test_wander`): edge of a shadow 96 mm (should be 95.9) and 9.8 mm (9.6); floor beside a long wall, light of the sky at 0.2, 1 and 2 m .592, .847, .947 (.598, .854, .947) with 256 looks; open floor, upright wall and a plate that looks down within 1 % with 64 looks. 128 looks of 1280 x 720 take 11 s on the processor; on a card not measured.
Limits: with few looks smooth things (roughness under .4) show the single lamps as beads (T); light goes from the ground to things, not from thing to thing.

- **Stripes on lit surfaces, or shadows that begin beside the thing? No fixed bias suits a whole scene (T):** in depth from 0 to 1, .0005 makes everything stripy, .003 still the walls that stand steep to the sun, .01 loses a leaf 3 cm above the ground completely. Pushing the point 1.5 texels along its normal (what `normalBias` does) is the best of the simple ways (at most .4 % falsely dark, but 5 % of the leaf's shadow missing). **Clean in all six scenes: compare along the planes of both, of what receives and of what throws the shadow.** For shaders of your own: beside the depth write its slope `vec2(dFdx(gl_FragCoord.z), dFdy(gl_FragCoord.z))`; for each neighbour texel take the smaller of the two offsets; tolerance = slope x 1.5 x 2^-`SUBPIXEL_BITS`. Copy from [shadow_two_planes.html](../examples/shadow_two_planes.html) and keep its notice: idea and shaders come from Ashen Engine (Apache 2.0), whose fixed tolerance of 1/128 texel fails on a coarse raster (up to 96 % falsely dark with 4 bits), so ask the machine.
- Large landscapes: `SunLight` from `three/addons/lights/SunLight.js`, two shadow pictures that follow the camera (R). Three also has light maps by ray tracing (`LightMapper.js`, `RayTracedRadiosity.js`), only with real WebGPU and the package `three-mesh-bvh` (R, not tried).

## 5. Environment picture

- `HDRLoader` (`RGBELoader` still works and warns). Set `mapping = THREE.EquirectangularReflectionMapping` and assign it to `scene.environment`; the PMREM step is no longer needed for a file (R).
- HDRLoader cuts every value at 65,504 (R, its line 373). The sun of a sky in real lux is brighter: keep it out of the picture and give it as a lamp.
- The mirror image in things is made at a quarter of the width of the file: 4096 pixels give 1024 per side of the cube (R). Too soft for a large polished thing in 4K.
- With WebGPURenderer the environment lights only Standard and Physical materials, not Lambert and Phong (R).

## 6. Sharp surfaces in 4K

- `texture.anisotropy = renderer.capabilities.getMaxAnisotropy()` (WebGPURenderer: `renderer.getMaxAnisotropy()`). The default is 1: of fine stripes on a floor nothing was left from the middle distance on; with 16 they kept 188 of 190 there and faded only far away (T, 3840 x 2160). More looks do not bring it back (T).
- Colour photos get `colorSpace = THREE.SRGBColorSpace`; normal, roughness, metal, height stay without (R). A map that is added after the first picture needs `material.needsUpdate = true` (R).
- The largest texture on the processor is 8192 (T).
- A light picture baked in Blender is upside down for glTF maps: `lm.repeat.set(1, -1); lm.offset.set(0, 1)` (T). A material with stored light must not get the light of the surroundings a second time.

## 7. Exact time, picture by picture

- Film time is `(f - 1) / fps` and nothing else. `THREE.Clock` warns (T). `THREE.Timer` is no help: `timer.update(milliseconds of the film)` subtracts the age of the page, `getElapsed()` gave -1.74 instead of .04 s (T).
- Recorded movement: `mixer.setTime(t)`, right in any order (T).
- The word `time` in TSL shaders follows the computer's clock. `studio/picture_gpu.js` sets it; by hand (T, on WebGL 2 and WebGPU; `_nodes` is private and may move in a later version):

```js
renderer.frameAutoUpdate = false;                                                // once
renderer._nodes.nodeFrame.time = 0; renderer.updateFrame(t);                     // before each look: every shader's `time` is exactly t
```

- Read the canvas in the same breath as the render: 300 ms later `toDataURL()` is empty under WebGL (T). From a WebGPU canvas `toDataURL()` was right and `drawImage(canvas)` black (T, by the processor).

## 8. Films with WebGPURenderer

`studio/picture_gpu.js` is `picture()` for node materials: `await pictureGPU({ renderer, scene, camera, at })`, then `window.READY = true`. `frames` takes it unchanged. T (`kit.py test test_picture_gpu`): motion blur of a flying bar right to the pixel, moved by `at()` or by the shader's `time`, on WebGL 2 and on WebGPU, twice the same picture. No lens opening yet.

```js
const pipe = new THREE.RenderPipeline(renderer), view = pass(scene, camera);          // r183: new name of PostProcessing; pass from 'three/tsl'
pipe.outputNode = dof(view.getTextureNode('output'), view.getViewZNode(), 5, 1, 1);   // from 'three/addons/tsl/display/DepthOfFieldNode.js': metres to the focus, metres until quite soft, size of the discs
pipe.outputColorTransform = false; pipe.needsUpdate = true; pipe.render();            // false = pure light, true = tone curve and sRGB, also into a render target
```

It runs like this (T; what the three numbers mean: R). Such screen effects guess (blur over edges, no shadows from outside the picture). For a film the many looks are truer: `picture()` has lens opening and blur, `wander()` the dark corners.

Shader displacement: build on `positionLocal` (it already carries skeleton and copies) and set `frustumCulled = false` (R). In `If()` and `Loop()` a changed JavaScript variable is not seen: write `const v = float(0).toVar()` and `v.assign(...)` (R). WebGPU gives 256 MB for one buffer and 128 MB for a storage buffer unless one asks for more: `new THREE.WebGPURenderer({ requiredLimits: { maxBufferSize, maxStorageBufferBindingSize } })` (R).

## 9. Splats without a further package (T)

```js
import { sRGBTransferEOTF, vec4 } from 'three/tsl';
import { GaussianSplat } from 'three/addons/objects/GaussianSplat.js';
import { GaussianSplatPLYLoader } from 'three/addons/loaders/GaussianSplatPLYLoader.js';                    // also SPZLoader, SPLATLoader, KSPLATLoader (R)
const s = new GaussianSplat(await new GaussianSplatPLYLoader().loadAsync('place.ply'), { antialiased: false }), raw = s.material.colorNode;   // WebGPURenderer only
s.material.colorNode = vec4(sRGBTransferEOTF(raw.rgb), raw.a); s.rotation.x = Math.PI; scene.add(s);        // without the decoding 128 shows as 188, washed out; without the turn the place lies upside down behind the camera
const catcher = new THREE.Mesh(new THREE.PlaneGeometry(8, 8), new THREE.ShadowMaterial({ opacity: .55 }));  // splats take no shadow and no light: lay this 4 mm above their ground, receiveShadow = true, renderOrder = 1
```

Tested with 200,000 made-up splats and a self-made PLY file: 2.2 s a look in 3840 x 2160 on the processor; splats and normal things hide each other correctly in depth. A place out of photos or a phone clip: `splats` (skill `footage`).

## 10. Renamed and removed

| from memory | now |
|---|---|
| `SSAOPass`, `SAOPass`, `GTAOPass`, `SSRPass`, `TAARenderPass`, `GammaCorrectionShader` | removed in r188 (T: files gone). Occlusion only for WebGPURenderer: `GTAONode.js`, `SSAONode.js`. End of a chain: `OutputPass` |
| `Refractor`, `Water2`, `ProgressiveLightMap`, `SubsurfaceScatteringShader` | removed in r188 (T: files gone) |
| `LightProbe` (T), `LightProbeGenerator` (R) | light nothing, warn. `LightProbeGridWebGL` / `LightProbeGrid` |
| `new Clock()` | film time, see 7. In a live page `Timer` |
| `WebGLMultipleRenderTargets` | gone (T): `new WebGLRenderTarget(w, h, { count: 2 })` |
| `WebGLCubeRenderTarget` in `three/webgpu` | gone (T): `CubeRenderTarget` |
| `reverseDepthBuffer` | `reversedDepthBuffer: true` (T: accepted), against flicker of far surfaces |
| `iridescenceThicknessRange` | two numbers, `...Minimum` and `...Maximum` (T: warns) |
| `renderAsync`, `clearAsync`, `detectSupportAsync` | the plain words, after `await renderer.init()` (R) |
| TSL `PI2`, `.label()`, `texture().uv()`, `rangeFog()` | `TWO_PI`, `.setName()`, `.sample()`, `fog(color, rangeFogFactor(near, far))` (R) |
| `three/examples/jsm/...`, `three/nodes` | `three/addons/...`, `three/tsl` (T: `three/nodes` is not in the package) |

For anything else read the page of threejs-skills itself: `https://raw.githubusercontent.com/CloudAI-X/threejs-skills/HEAD/skills/threejs-TOPIC/SKILL.md` with TOPIC = fundamentals, geometry, materials, lighting, textures, animation, loaders, shaders, postprocessing, interaction, performance, react-three-fiber, asset-pipeline, webxr, labels, physics, audio, exporters. All 126 import lines outside its lists of mistakes exist in 0.188 (T). It is written for web pages (endless loop, window size, React), not for films.
