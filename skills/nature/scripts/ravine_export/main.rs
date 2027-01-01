//! ravine_export OUT_FOLDER   -> *.verts (24 bytes each: x y z as f32; normal and bending as i8; colour and kind as u8; u v as u16), *.idx (u32), *.shoots (moss), scene.txt
//! Adapted from src/lib.rs of Ravine (MIT, Copyright (c) 2026 DIffusion Studio Inc.,
//! https://github.com/diffusionstudio/procedural-webgpu-vegitation): the same steps without the browser. ravine_build.py
//! puts this file beside unchanged copies of the other files of that project and builds it.
#![allow(dead_code)]
mod camera;
mod contacts;
mod cushion;
mod deposits;
mod drift;
mod flora;
mod geology;
mod hydraulics;
mod joints;
mod lens;
mod lighting;
mod math;
mod mesh;
mod relief;
mod seepage;
mod shelf;
mod shelter;
mod spalls;
mod support;
mod water;
use std::{fs, io::Write, path::Path, time::Instant};

fn main() {
    let out = std::env::args().nth(1).expect("ravine_export OUT_FOLDER");
    fs::create_dir_all(&out).unwrap();
    let t = Instant::now();
    let say = |s: &str| println!("RAVINE {:5.0} s  {s}", t.elapsed().as_secs_f32());
    let stone = geology::Stone::new();
    let mut ground = mesh::Mesh::sized(10_971_000, 500_000);
    let mut leaves = mesh::Mesh::sized(10_936_000, 13_220_000);
    stone.mesh(&mut ground);
    let count = ground.verts.len();
    stone.refine(&mut ground);
    ground.idx.reserve_exact(3 * 20_610_000 - ground.idx.len());
    spalls::fracture(&stone, &mut ground);
    let rock_triangles = ground.idx.len() / 3;
    say("rock");
    let support = support::Support::new(&ground);
    seepage::drain(&stone, &support, &mut ground);
    let soil = geology::soil(&mut ground);
    let mut forest = flora::Grove::new(&stone, &mut ground, &mut leaves, soil, &support);
    forest.canopy();
    forest.colonize(count);
    let mut cover = deposits::Alluvium::default();
    forest.detail(&mut cover);
    forest.outcrops(count);
    forest.spray_garden(count);
    say("canopy");
    let crown = std::mem::replace(forest.leaves, mesh::Mesh::sized(10_770_000, 14_170_000));
    forest.cliff_garden();
    forest.ledges(rock_triangles);
    forest.pockets(rock_triangles);
    forest.rain_roots();
    forest.crevices(rock_triangles);
    forest.cushions(rock_triangles);
    forest.periphyton(rock_triangles);
    forest.understory();
    forest.rain_fringe();
    forest.talus_colony();
    say("banks and cliffs");
    let mut banks = std::mem::replace(forest.leaves, mesh::Mesh::sized(10_826_000, 14_260_000));
    forest.water_moss(rock_triangles);
    forest.shelf_plants(rock_triangles);
    let start = forest.wood.idx.len();
    let mut cover = deposits::sediment(&stone, forest.wood, soil, &support, cover);
    let mut gravel = deposits::Gravel::from_mesh(forest.wood, start);
    forest.grass_beds(&gravel, &mut cover);
    forest.streambed(&mut gravel, &mut cover);
    drop(gravel);
    let water = std::mem::replace(forest.leaves, mesh::Mesh::sized(3_741_000, 4_862_000));
    say("river bed");
    forest.flush();
    forest.timber.wounds(&stone);
    forest.timber.colliders(&mut forest.wood.stems);
    let timber = forest.timber.surface();
    forest.tree_garden(&timber, &mut banks.shoots);
    let mut layers = [crown, banks, water, leaves];
    say("forest");
    deposits::occlude(&stone, &mut ground, &mut layers);
    let [crown, banks, water, flush] = layers;
    let mut info = String::new();
    for (name, m) in [("ground", &ground), ("timber", &timber), ("crown", &crown), ("banks", &banks), ("water_plants", &water), ("flush", &flush)] {
        let w = |e: &str, b: &[u8]| fs::File::create(Path::new(&out).join(format!("{name}.{e}"))).unwrap().write_all(b).unwrap();
        w("verts", bytemuck::cast_slice(&m.verts));
        w("idx", bytemuck::cast_slice(&m.idx));
        if !m.shoots.is_empty() { w("shoots", bytemuck::cast_slice(&m.shoots)); }
        let line = format!("{name}: {} corners, {} triangles, {} moss shoots", m.verts.len(), m.idx.len() / 3, m.shoots.len());
        say(&line);
        info += &(line + "\n");
    }
    // the falling water: middle of the jet, speed, age for every ten centimetres
    for i in 0..48 { let (c, v, a) = hydraulics::jet_at(4.769 - i as f32 * 0.1); info += &format!("jet {} {} {} {} {} {} {}\n", c.x, c.y, c.z, v.x, v.y, v.z, a); }
    for i in 0..140 { let z = 6. + i as f32 * 0.25; info += &format!("river {} {} {}\n", z, hydraulics::grade(z), hydraulics::thalweg(z)); }
    fs::write(Path::new(&out).join("scene.txt"), info).unwrap();
    say("written");
}
