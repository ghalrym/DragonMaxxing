"""Procedural Cycles shaders for Vaelthor, the Obsidian Sun — richly dark, cinematic volcanic realism."""

import bpy


def _new_mat(name):
    mat = bpy.data.materials.new(name=name)
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (950, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (580, 0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat, nt, bsdf, out


def _set_input(node, name, value):
    if isinstance(name, int):
        if 0 <= name < len(node.inputs):
            node.inputs[name].default_value = value
    elif name in node.inputs:
        node.inputs[name].default_value = value


def _set_ramp(ramp, stops):
    """Safely configure a ColorRamp with arbitrary sorted (pos, rgba) stops (avoids element re-index bug!)."""
    cr = ramp.color_ramp
    while len(cr.elements) > 2:
        cr.elements.remove(cr.elements[-1])
    cr.elements[0].position = stops[0][0]
    cr.elements[0].color = stops[0][1]
    cr.elements[1].position = stops[-1][0]
    cr.elements[1].color = stops[-1][1]
    for pos, col in stops[1:-1]:
        el = cr.elements.new(pos)
        el.color = col


def make_dragon_scales_material():
    """Deep volcanic obsidian dragon armor with fine flowing Voronoi scales, subtle gilded-bronze/emerald iridescence, and crisp glossy ridges."""
    mat, nt, bsdf, _ = _new_mat("Mat_DragonScales")

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    tex_coord.location = (-1300, 0)

    warp_noise = nt.nodes.new("ShaderNodeTexNoise")
    warp_noise.location = (-1040, -160)
    _set_input(warp_noise, "Scale", 6.5)
    _set_input(warp_noise, "Detail", 4.0)
    _set_input(warp_noise, "Roughness", 0.52)
    nt.links.new(tex_coord.outputs["Object"], warp_noise.inputs["Vector"])

    mix_warp = nt.nodes.new("ShaderNodeMix")
    mix_warp.data_type = "VECTOR"
    mix_warp.location = (-820, 0)
    _set_input(mix_warp, "Factor", 0.065)
    nt.links.new(tex_coord.outputs["Object"], mix_warp.inputs["A"])
    nt.links.new(warp_noise.outputs["Color"], mix_warp.inputs["B"])

    # Finer overlapping reptilian scales (not chunky polygons!)
    vor_edge = nt.nodes.new("ShaderNodeTexVoronoi")
    vor_edge.location = (-580, -80)
    vor_edge.feature = "DISTANCE_TO_EDGE"
    _set_input(vor_edge, "Scale", 34.0)
    _set_input(vor_edge, "Randomness", 0.58)
    nt.links.new(mix_warp.outputs["Result"], vor_edge.inputs["Vector"])

    vor_f1 = nt.nodes.new("ShaderNodeTexVoronoi")
    vor_f1.location = (-580, 160)
    vor_f1.feature = "F1"
    _set_input(vor_f1, "Scale", 34.0)
    _set_input(vor_f1, "Randomness", 0.58)
    nt.links.new(mix_warp.outputs["Result"], vor_f1.inputs["Vector"])

    micro = nt.nodes.new("ShaderNodeTexNoise")
    micro.location = (-580, -340)
    _set_input(micro, "Scale", 120.0)
    _set_input(micro, "Detail", 6.0)
    _set_input(micro, "Roughness", 0.62)
    nt.links.new(tex_coord.outputs["Object"], micro.inputs["Vector"])

    macro = nt.nodes.new("ShaderNodeTexNoise")
    macro.location = (-580, 420)
    _set_input(macro, "Scale", 1.6)
    _set_input(macro, "Detail", 3.0)
    nt.links.new(tex_coord.outputs["Object"], macro.inputs["Vector"])

    # Smooth domed scale profile (0 deep crevice, 1 glossy rounded crown)
    ramp_edge = nt.nodes.new("ShaderNodeValToRGB")
    ramp_edge.location = (-300, -80)
    ramp_edge.color_ramp.interpolation = "EASE"
    ramp_edge.color_ramp.elements[0].position = 0.02
    ramp_edge.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    ramp_edge.color_ramp.elements[1].position = 0.28
    ramp_edge.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
    nt.links.new(vor_edge.outputs["Distance"], ramp_edge.inputs["Fac"])

    # Rich dark volcanic obsidian palette with hints of smoked iron and warm dark bronze
    ramp_col = nt.nodes.new("ShaderNodeValToRGB")
    ramp_col.location = (-300, 320)
    _set_ramp(ramp_col, [
        (0.22, (0.010, 0.010, 0.013, 1.0)),  # Jet obsidian
        (0.56, (0.026, 0.022, 0.024, 1.0)),  # Charcoal volcanic slate
        (0.84, (0.068, 0.038, 0.022, 1.0)),  # Subtle dark bronze warmth
    ])
    nt.links.new(macro.outputs["Fac"], ramp_col.inputs["Fac"])

    # Subtle per-scale brightness variation for organic sparkle
    sep_rand = nt.nodes.new("ShaderNodeSeparateColor")
    sep_rand.location = (-300, 130)
    nt.links.new(vor_f1.outputs["Color"], sep_rand.inputs["Color"])

    map_rand = nt.nodes.new("ShaderNodeMapRange")
    map_rand.location = (-120, 130)
    _set_input(map_rand, "From Min", 0.0)
    _set_input(map_rand, "From Max", 1.0)
    _set_input(map_rand, "To Min", 0.65)
    _set_input(map_rand, "To Max", 1.25)
    nt.links.new(sep_rand.outputs["Red"], map_rand.inputs["Value"])

    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.location = (-300, 560)
    ao.samples = 8
    _set_input(ao, "Distance", 0.65)

    mul_crevice = nt.nodes.new("ShaderNodeMix")
    mul_crevice.data_type = "RGBA"
    mul_crevice.blend_type = "MULTIPLY"
    mul_crevice.location = (60, 260)
    _set_input(mul_crevice, "Factor", 0.78)
    nt.links.new(ramp_col.outputs["Color"], mul_crevice.inputs["A"])
    nt.links.new(ramp_edge.outputs["Color"], mul_crevice.inputs["B"])

    mul_ao = nt.nodes.new("ShaderNodeMix")
    mul_ao.data_type = "RGBA"
    mul_ao.blend_type = "MULTIPLY"
    mul_ao.location = (260, 260)
    _set_input(mul_ao, "Factor", 0.85)
    nt.links.new(mul_crevice.outputs["Result"], mul_ao.inputs["A"])
    nt.links.new(ao.outputs["Color"], mul_ao.inputs["B"])
    nt.links.new(mul_ao.outputs["Result"], bsdf.inputs["Base Color"])

    # Crisp specular scale crowns (0.20) vs deep matte valleys (0.68)
    map_rough = nt.nodes.new("ShaderNodeMapRange")
    map_rough.location = (200, -40)
    _set_input(map_rough, "From Min", 0.0)
    _set_input(map_rough, "From Max", 1.0)
    _set_input(map_rough, "To Min", 0.68)
    _set_input(map_rough, "To Max", 0.21)
    nt.links.new(ramp_edge.outputs["Color"], map_rough.inputs["Value"])
    nt.links.new(map_rough.outputs["Result"], bsdf.inputs["Roughness"])

    _set_input(bsdf, "Metallic", 0.48)
    _set_input(bsdf, "Specular IOR Level", 0.72)
    _set_input(bsdf, "Coat Weight", 0.42)
    _set_input(bsdf, "Coat Roughness", 0.18)
    _set_input(bsdf, "Thin Film Thickness", 360.0)
    _set_input(bsdf, "Thin Film IOR", 1.52)

    # Refined bump: crisp yet silky (no harsh triangular faceting!)
    math_dome = nt.nodes.new("ShaderNodeMath")
    math_dome.operation = "MULTIPLY"
    math_dome.location = (-20, -240)
    _set_input(math_dome, 1, 0.75)
    nt.links.new(ramp_edge.outputs["Color"], math_dome.inputs[0])

    math_mic = nt.nodes.new("ShaderNodeMath")
    math_mic.operation = "MULTIPLY"
    math_mic.location = (-20, -390)
    _set_input(math_mic, 1, 0.12)
    nt.links.new(micro.outputs["Fac"], math_mic.inputs[0])

    math_comb = nt.nodes.new("ShaderNodeMath")
    math_comb.operation = "ADD"
    math_comb.location = (180, -280)
    nt.links.new(math_dome.outputs["Value"], math_comb.inputs[0])
    nt.links.new(math_mic.outputs["Value"], math_comb.inputs[1])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.location = (370, -240)
    _set_input(bump, "Strength", 0.52)
    _set_input(bump, "Distance", 0.018)
    nt.links.new(math_comb.outputs["Value"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def make_belly_scutes_material():
    """Dark tarnished antique bronze-obsidian ventral armor plates with deep shadowed seams."""
    mat, nt, bsdf, _ = _new_mat("Mat_BellyScutes")

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    tex_coord.location = (-900, 0)

    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.location = (-640, 120)
    _set_input(noise, "Scale", 16.0)
    _set_input(noise, "Detail", 6.0)
    _set_input(noise, "Roughness", 0.6)
    nt.links.new(tex_coord.outputs["Object"], noise.inputs["Vector"])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.location = (-360, 180)
    ramp.color_ramp.elements[0].position = 0.25
    ramp.color_ramp.elements[0].color = (0.045, 0.025, 0.014, 1.0)
    ramp.color_ramp.elements[1].position = 0.80
    ramp.color_ramp.elements[1].color = (0.20, 0.115, 0.052, 1.0)
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])

    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.location = (-360, 420)
    ao.samples = 8
    _set_input(ao, "Distance", 0.45)

    mul = nt.nodes.new("ShaderNodeMix")
    mul.data_type = "RGBA"
    mul.blend_type = "MULTIPLY"
    mul.location = (80, 220)
    _set_input(mul, "Factor", 0.90)
    nt.links.new(ramp.outputs["Color"], mul.inputs["A"])
    nt.links.new(ao.outputs["Color"], mul.inputs["B"])
    nt.links.new(mul.outputs["Result"], bsdf.inputs["Base Color"])

    _set_input(bsdf, "Metallic", 0.72)
    _set_input(bsdf, "Roughness", 0.30)
    _set_input(bsdf, "Coat Weight", 0.32)
    _set_input(bsdf, "Coat Roughness", 0.22)

    bump = nt.nodes.new("ShaderNodeBump")
    bump.location = (220, -160)
    _set_input(bump, "Strength", 0.32)
    _set_input(bump, "Distance", 0.015)
    nt.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def make_horns_claws_material():
    """Smoked volcanic bronze-ash roots grading smoothly into gleaming obsidian-black keratin tips."""
    mat, nt, bsdf, _ = _new_mat("Mat_HornsClaws")

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    tex_coord.location = (-1000, 0)

    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    sep.location = (-780, 180)
    nt.links.new(tex_coord.outputs["UV"], sep.inputs["Vector"])

    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.location = (-600, -240)
    wave.wave_type = "BANDS"
    wave.bands_direction = "Y"
    _set_input(wave, "Scale", 16.0)
    _set_input(wave, "Distortion", 2.0)
    _set_input(wave, "Detail", 4.0)
    nt.links.new(tex_coord.outputs["UV"], wave.inputs["Vector"])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.location = (-440, 200)
    _set_ramp(ramp, [
        (0.05, (0.115, 0.072, 0.042, 1.0)),  # Smoked dark bone-bronze base
        (0.42, (0.042, 0.028, 0.022, 1.0)),  # Dark charcoal keratin
        (0.85, (0.010, 0.009, 0.012, 1.0)),  # Razor polished obsidian tip
    ])
    nt.links.new(sep.outputs["Y"], ramp.inputs["Fac"])

    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    _set_input(bsdf, "Metallic", 0.28)
    _set_input(bsdf, "Roughness", 0.24)
    _set_input(bsdf, "Coat Weight", 0.55)
    _set_input(bsdf, "Coat Roughness", 0.14)

    bump = nt.nodes.new("ShaderNodeBump")
    bump.location = (220, -180)
    _set_input(bump, "Strength", 0.28)
    _set_input(bump, "Distance", 0.014)
    nt.links.new(wave.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def make_wing_membrane_material():
    """Smoky dark oxblood-charcoal leather wing membranes with dark branching veins and dramatic fiery amber translucency when backlit."""
    mat, nt, bsdf, out = _new_mat("Mat_WingMembrane")

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    tex_coord.location = (-1250, 0)

    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    sep.location = (-980, 240)
    nt.links.new(tex_coord.outputs["UV"], sep.inputs["Vector"])

    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.location = (-980, -40)
    _set_input(noise, "Scale", 5.5)
    _set_input(noise, "Detail", 7.0)
    _set_input(noise, "Roughness", 0.65)
    _set_input(noise, "Distortion", 0.8)
    nt.links.new(tex_coord.outputs["Object"], noise.inputs["Vector"])

    # Strong organic vein webbing
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.location = (-980, -320)
    vor.feature = "DISTANCE_TO_EDGE"
    _set_input(vor, "Scale", 6.8)
    _set_input(vor, "Randomness", 0.88)
    nt.links.new(noise.outputs["Color"], vor.inputs["Vector"])

    ramp_vein = nt.nodes.new("ShaderNodeValToRGB")
    ramp_vein.location = (-680, -320)
    ramp_vein.color_ramp.elements[0].position = 0.0
    ramp_vein.color_ramp.elements[0].color = (0.04, 0.015, 0.015, 1.0)
    ramp_vein.color_ramp.elements[1].position = 0.16
    ramp_vein.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
    nt.links.new(vor.outputs["Distance"], ramp_vein.inputs["Fac"])

    # Fine leathery stretch creases along membrane
    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.location = (-680, -540)
    wave.wave_type = "BANDS"
    wave.bands_direction = "X"
    _set_input(wave, "Scale", 14.0)
    _set_input(wave, "Distortion", 3.2)
    _set_input(wave, "Detail", 5.0)
    nt.links.new(tex_coord.outputs["UV"], wave.inputs["Vector"])

    # Dark moody crimson-obsidian base fading slightly warmer toward thin middle
    ramp_col = nt.nodes.new("ShaderNodeValToRGB")
    ramp_col.location = (-620, 220)
    _set_ramp(ramp_col, [
        (0.04, (0.024, 0.010, 0.011, 1.0)),  # Smoky obsidian near bone
        (0.42, (0.11, 0.018, 0.012, 1.0)),   # Deep oxblood leather
        (0.88, (0.20, 0.042, 0.014, 1.0)),   # Translucent ember edge
    ])
    nt.links.new(sep.outputs["Y"], ramp_col.inputs["Fac"])

    mix_col = nt.nodes.new("ShaderNodeMix")
    mix_col.data_type = "RGBA"
    mix_col.blend_type = "MULTIPLY"
    mix_col.location = (-260, 180)
    _set_input(mix_col, "Factor", 0.78)
    nt.links.new(ramp_col.outputs["Color"], mix_col.inputs["A"])
    nt.links.new(ramp_vein.outputs["Color"], mix_col.inputs["B"])

    nt.links.new(mix_col.outputs["Result"], bsdf.inputs["Base Color"])
    _set_input(bsdf, "Roughness", 0.56)
    _set_input(bsdf, "Specular IOR Level", 0.42)
    _set_input(bsdf, "Subsurface Weight", 0.18)
    _set_input(bsdf, "Subsurface Scale", 0.05)
    _set_input(bsdf, "Subsurface Radius", (1.0, 0.22, 0.04))

    # Combine leather grain + veins + stretch creases into bump
    m_v = nt.nodes.new("ShaderNodeMath")
    m_v.operation = "MULTIPLY"
    m_v.location = (-360, -400)
    _set_input(m_v, 1, 0.55)
    nt.links.new(ramp_vein.outputs["Color"], m_v.inputs[0])

    m_add = nt.nodes.new("ShaderNodeMath")
    m_add.operation = "ADD"
    m_add.location = (-160, -420)
    nt.links.new(m_v.outputs["Value"], m_add.inputs[0])
    nt.links.new(wave.outputs["Fac"], m_add.inputs[1])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.location = (120, -320)
    _set_input(bump, "Strength", 0.45)
    _set_input(bump, "Distance", 0.025)
    nt.links.new(m_add.outputs["Value"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    # Rich dark-crimson backlit translucency (NOT washed-out salmon!)
    translucent = nt.nodes.new("ShaderNodeBsdfTranslucent")
    translucent.location = (580, -320)
    trans_ramp = nt.nodes.new("ShaderNodeValToRGB")
    trans_ramp.location = (-100, -140)
    trans_ramp.color_ramp.elements[0].position = 0.05
    trans_ramp.color_ramp.elements[0].color = (0.04, 0.008, 0.005, 1.0)
    trans_ramp.color_ramp.elements[1].position = 0.78
    trans_ramp.color_ramp.elements[1].color = (0.90, 0.16, 0.018, 1.0)
    nt.links.new(noise.outputs["Fac"], trans_ramp.inputs["Fac"])

    trans_mul = nt.nodes.new("ShaderNodeMix")
    trans_mul.data_type = "RGBA"
    trans_mul.blend_type = "MULTIPLY"
    trans_mul.location = (220, -180)
    _set_input(trans_mul, "Factor", 0.90)
    nt.links.new(trans_ramp.outputs["Color"], trans_mul.inputs["A"])
    nt.links.new(ramp_vein.outputs["Color"], trans_mul.inputs["B"])
    nt.links.new(trans_mul.outputs["Result"], translucent.inputs["Color"])
    nt.links.new(bump.outputs["Normal"], translucent.inputs["Normal"])

    mix_shader = nt.nodes.new("ShaderNodeMixShader")
    mix_shader.location = (780, 0)
    _set_input(mix_shader, "Fac", 0.42)
    nt.links.new(bsdf.outputs["BSDF"], mix_shader.inputs[1])
    nt.links.new(translucent.outputs["BSDF"], mix_shader.inputs[2])
    nt.links.new(mix_shader.outputs["Shader"], out.inputs["Surface"])

    return mat


def make_eye_material():
    """Haunting molten-amber reptilian iris set inside a dark obsidian sclera, with crisp vertical black slit pupil (saturated gold under AgX!)."""
    mat, nt, bsdf, _ = _new_mat("Mat_DragonEye")

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    tex_coord.location = (-1050, 0)

    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.location = (-840, 0)
    _set_input(mapping, "Location", (-0.5, -0.5, -0.5))
    nt.links.new(tex_coord.outputs["Generated"], mapping.inputs["Vector"])

    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    sep.location = (-620, 0)
    nt.links.new(mapping.outputs["Vector"], sep.inputs["Vector"])

    # Compute slit distance (narrow vertical black pupil)
    sx = nt.nodes.new("ShaderNodeMath")
    sx.operation = "MULTIPLY"
    sx.location = (-400, 180)
    _set_input(sx, 1, 14.0)
    nt.links.new(sep.outputs["X"], sx.inputs[0])
    sx2 = nt.nodes.new("ShaderNodeMath")
    sx2.operation = "POWER"
    sx2.location = (-220, 180)
    _set_input(sx2, 1, 2.0)
    nt.links.new(sx.outputs["Value"], sx2.inputs[0])

    sz = nt.nodes.new("ShaderNodeMath")
    sz.operation = "MULTIPLY"
    sz.location = (-400, 20)
    _set_input(sz, 1, 3.0)
    nt.links.new(sep.outputs["Z"], sz.inputs[0])
    sz2 = nt.nodes.new("ShaderNodeMath")
    sz2.operation = "POWER"
    sz2.location = (-220, 20)
    _set_input(sz2, 1, 2.0)
    nt.links.new(sz.outputs["Value"], sz2.inputs[0])

    slit_add = nt.nodes.new("ShaderNodeMath")
    slit_add.operation = "ADD"
    slit_add.location = (-40, 110)
    nt.links.new(sx2.outputs["Value"], slit_add.inputs[0])
    nt.links.new(sz2.outputs["Value"], slit_add.inputs[1])

    # Circular iris mask so edges stay dark obsidian instead of glowing golfball!
    rx = nt.nodes.new("ShaderNodeMath")
    rx.operation = "POWER"
    rx.location = (-400, -180)
    _set_input(rx, 1, 2.0)
    nt.links.new(sep.outputs["X"], rx.inputs[0])

    rz = nt.nodes.new("ShaderNodeMath")
    rz.operation = "POWER"
    rz.location = (-400, -340)
    _set_input(rz, 1, 2.0)
    nt.links.new(sep.outputs["Z"], rz.inputs[0])

    rad_add = nt.nodes.new("ShaderNodeMath")
    rad_add.operation = "ADD"
    rad_add.location = (-220, -260)
    nt.links.new(rx.outputs["Value"], rad_add.inputs[0])
    nt.links.new(rz.outputs["Value"], rad_add.inputs[1])

    # Slit pupil ramp: 0=black pupil, 1=blazing saturated gold->amber iris
    ramp_iris = nt.nodes.new("ShaderNodeValToRGB")
    ramp_iris.location = (130, 140)
    _set_ramp(ramp_iris, [
        (0.28, (0.004, 0.002, 0.002, 1.0)),  # Jet-black razor vertical pupil
        (0.44, (1.0, 0.44, 0.006, 1.0)),     # Saturated liquid molten gold ring!
        (0.88, (0.68, 0.085, 0.002, 1.0)),   # Deep fiery ember-amber edge
    ])
    nt.links.new(slit_add.outputs["Value"], ramp_iris.inputs["Fac"])

    # Outer dark sclera vignette mask (keeps iris fiercely framed!)
    ramp_mask = nt.nodes.new("ShaderNodeValToRGB")
    ramp_mask.location = (130, -240)
    ramp_mask.color_ramp.elements[0].position = 0.085
    ramp_mask.color_ramp.elements[0].color = (1.0, 1.0, 1.0, 1.0)
    ramp_mask.color_ramp.elements[1].position = 0.165
    ramp_mask.color_ramp.elements[1].color = (0.03, 0.012, 0.008, 1.0)
    nt.links.new(rad_add.outputs["Value"], ramp_mask.inputs["Fac"])

    mul_eye = nt.nodes.new("ShaderNodeMix")
    mul_eye.data_type = "RGBA"
    mul_eye.blend_type = "MULTIPLY"
    mul_eye.location = (370, 40)
    _set_input(mul_eye, "Factor", 1.0)
    nt.links.new(ramp_iris.outputs["Color"], mul_eye.inputs["A"])
    nt.links.new(ramp_mask.outputs["Color"], mul_eye.inputs["B"])

    nt.links.new(mul_eye.outputs["Result"], bsdf.inputs["Base Color"])
    nt.links.new(mul_eye.outputs["Result"], bsdf.inputs["Emission Color"])
    # Moderate emission keeps rich fiery gold saturation under AgX instead of clipping to white!
    _set_input(bsdf, "Emission Strength", 2.8)
    _set_input(bsdf, "Roughness", 0.02)
    _set_input(bsdf, "Coat Weight", 1.0)
    _set_input(bsdf, "Coat Roughness", 0.01)

    return mat


def make_teeth_material():
    """Weathered bone-ivory fangs darkened subtly at roots."""
    mat, nt, bsdf, _ = _new_mat("Mat_Teeth")
    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    tex_coord.location = (-650, 0)
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.location = (-420, 0)
    _set_input(noise, "Scale", 22.0)
    nt.links.new(tex_coord.outputs["Object"], noise.inputs["Vector"])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.location = (-160, 120)
    ramp.color_ramp.elements[0].position = 0.25
    ramp.color_ramp.elements[0].color = (0.34, 0.25, 0.16, 1.0)
    ramp.color_ramp.elements[1].position = 0.80
    ramp.color_ramp.elements[1].color = (0.72, 0.64, 0.48, 1.0)
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    _set_input(bsdf, "Roughness", 0.18)
    _set_input(bsdf, "Coat Weight", 0.72)
    _set_input(bsdf, "Coat Roughness", 0.09)
    return mat


def make_inner_mouth_ember_material():
    """Deep wet obsidian-crimson throat with restrained smoldering furnace glow."""
    mat, nt, bsdf, _ = _new_mat("Mat_InnerFire")
    _set_input(bsdf, "Base Color", (0.09, 0.012, 0.010, 1.0))
    _set_input(bsdf, "Roughness", 0.22)
    _set_input(bsdf, "Coat Weight", 0.65)
    _set_input(bsdf, "Emission Color", (1.0, 0.24, 0.018, 1.0))
    _set_input(bsdf, "Emission Strength", 4.2)
    return mat


def make_throat_ember_material():
    """Subtle deep molten-orange furnace glow strictly hidden deep in crevices."""
    mat, nt, bsdf, _ = _new_mat("Mat_EmberCore")
    _set_input(bsdf, "Base Color", (0.14, 0.02, 0.008, 1.0))
    _set_input(bsdf, "Emission Color", (1.0, 0.30, 0.02, 1.0))
    _set_input(bsdf, "Emission Strength", 6.5)
    return mat


def make_basalt_material():
    """Authentic dark fractured volcanic basalt stone — NO cheesy uniform Voronoi crack mosaic!"""
    mat, nt, bsdf, _ = _new_mat("Mat_VolcanicBasalt")

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    tex_coord.location = (-1000, 0)

    noise_big = nt.nodes.new("ShaderNodeTexNoise")
    noise_big.location = (-780, 120)
    _set_input(noise_big, "Scale", 1.8)
    _set_input(noise_big, "Detail", 10.0)
    _set_input(noise_big, "Roughness", 0.72)
    nt.links.new(tex_coord.outputs["Object"], noise_big.inputs["Vector"])

    noise_fine = nt.nodes.new("ShaderNodeTexNoise")
    noise_fine.location = (-780, -180)
    _set_input(noise_fine, "Scale", 16.0)
    _set_input(noise_fine, "Detail", 8.0)
    _set_input(noise_fine, "Roughness", 0.68)
    nt.links.new(tex_coord.outputs["Object"], noise_fine.inputs["Vector"])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.location = (-440, 120)
    ramp.color_ramp.elements[0].position = 0.22
    ramp.color_ramp.elements[0].color = (0.015, 0.016, 0.020, 1.0)
    ramp.color_ramp.elements[1].position = 0.78
    ramp.color_ramp.elements[1].color = (0.068, 0.062, 0.064, 1.0)
    nt.links.new(noise_big.outputs["Fac"], ramp.inputs["Fac"])

    ao = nt.nodes.new("ShaderNodeAmbientOcclusion")
    ao.location = (-440, 380)
    ao.samples = 8
    _set_input(ao, "Distance", 1.2)

    mul = nt.nodes.new("ShaderNodeMix")
    mul.data_type = "RGBA"
    mul.blend_type = "MULTIPLY"
    mul.location = (-80, 220)
    _set_input(mul, "Factor", 0.85)
    nt.links.new(ramp.outputs["Color"], mul.inputs["A"])
    nt.links.new(ao.outputs["Color"], mul.inputs["B"])
    nt.links.new(mul.outputs["Result"], bsdf.inputs["Base Color"])

    _set_input(bsdf, "Roughness", 0.66)
    _set_input(bsdf, "Specular IOR Level", 0.45)

    m_add = nt.nodes.new("ShaderNodeMath")
    m_add.operation = "ADD"
    m_add.location = (-100, -140)
    nt.links.new(noise_big.outputs["Fac"], m_add.inputs[0])
    nt.links.new(noise_fine.outputs["Fac"], m_add.inputs[1])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.location = (220, -140)
    _set_input(bump, "Strength", 0.72)
    _set_input(bump, "Distance", 0.06)
    nt.links.new(m_add.outputs["Value"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def make_lava_material():
    """Mostly cooled black volcanic crust cut by restrained, realistic smoldering amber-crimson lava rivers."""
    mat, nt, bsdf, _ = _new_mat("Mat_Lava")

    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    tex_coord.location = (-950, 0)

    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.location = (-700, 0)
    _set_input(noise, "Scale", 0.42)
    _set_input(noise, "Detail", 8.0)
    _set_input(noise, "Roughness", 0.68)
    _set_input(noise, "Distortion", 2.4)
    nt.links.new(tex_coord.outputs["Object"], noise.inputs["Vector"])

    # 80% dark cooled volcanic crust, 20% glowing molten rivers!
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.location = (-360, 0)
    _set_ramp(ramp, [
        (0.54, (0.008, 0.006, 0.008, 1.0)),
        (0.65, (0.50, 0.045, 0.004, 1.0)),
        (0.76, (1.0, 0.32, 0.018, 1.0)),
    ])
    nt.links.new(noise.outputs["Fac"], ramp.inputs["Fac"])

    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(ramp.outputs["Color"], bsdf.inputs["Emission Color"])
    _set_input(bsdf, "Emission Strength", 6.2)
    _set_input(bsdf, "Roughness", 0.88)
    return mat


def make_ember_particle_material():
    """Delicate deep amber-orange floating spark motes."""
    mat, nt, bsdf, _ = _new_mat("Mat_EmberSpark")
    _set_input(bsdf, "Base Color", (1.0, 0.28, 0.02, 1.0))
    _set_input(bsdf, "Emission Color", (1.0, 0.34, 0.03, 1.0))
    _set_input(bsdf, "Emission Strength", 11.0)
    return mat


def build_all_materials():
    return {
        "scales": make_dragon_scales_material(),
        "belly": make_belly_scutes_material(),
        "horns": make_horns_claws_material(),
        "membrane": make_wing_membrane_material(),
        "eye": make_eye_material(),
        "teeth": make_teeth_material(),
        "inner_fire": make_inner_mouth_ember_material(),
        "ember_core": make_throat_ember_material(),
        "basalt": make_basalt_material(),
        "lava": make_lava_material(),
        "spark": make_ember_particle_material(),
    }
