"""Author a single editable level in Unreal Editor."""

import math
import random
import unicodedata

import unreal as ue

import exploration_layout as layout

ROOT = "/Game/Exploration"
MAP = f"{ROOT}/Maps/LangDauNguon"
MESH = "/Engine/BasicShapes"


def vec(x=0, y=0, z=0):
    return ue.Vector(x, y, z)


def color(hex_value):
    components = [int(hex_value[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return ue.LinearColor(*(c / 12.92 if c < 0.04045 else ((c + 0.055) / 1.055) ** 2.4
                            for c in components), 1)


def ground(x, y, z=0):
    return vec(x * 100, y * 100, (layout.ground_surface(x, y) + z) * 100)


def configure_terrain_collision(mesh):
    body = mesh.get_editor_property("body_setup")
    if body is None:
        raise RuntimeError("Valley terrain has no collision body")
    mesh.modify()
    body.set_editor_property("collision_trace_flag", ue.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
    body.set_editor_property("double_sided_geometry", True)


def add_ambient_material_color(material):
    editor = ue.MaterialEditingLibrary
    emissive = ue.MaterialProperty.MP_EMISSIVE_COLOR
    if editor.get_material_property_input_node(material, emissive) is None:
        base = editor.get_material_property_input_node(material, ue.MaterialProperty.MP_BASE_COLOR)
        ambient = editor.create_material_expression(material, ue.MaterialExpressionMultiply, 0, 220)
        ambient.set_editor_property("const_b", 0.72)
        if not editor.connect_material_expressions(base, "", ambient, "A"):
            raise RuntimeError(f"Could not connect ambient color on {material.get_name()}")
        editor.connect_material_property(ambient, "", emissive)


def sign_text(text):
    # The engine's distance-field text font has a limited Latin glyph set.
    text = text.replace("đ", "d").replace("Đ", "D")
    return "".join(char for char in unicodedata.normalize("NFD", text)
                   if not unicodedata.combining(char))


class WorldBuilder:
    def __init__(self):
        self.levels = ue.get_editor_subsystem(ue.LevelEditorSubsystem)
        self.actors = ue.get_editor_subsystem(ue.EditorActorSubsystem)
        self.assets = ue.get_editor_subsystem(ue.EditorAssetSubsystem)
        self.tools = ue.AssetToolsHelpers.get_asset_tools()
        self.meshes = {name: ue.load_asset(f"{MESH}/{name}")
                       for name in ("Cube", "Sphere", "Cylinder", "Cone")}
        self.materials = {}

    def material(self, name, hex_value=None, glow=0):
        asset_path = f"{ROOT}/Materials/{name}"
        if name in self.materials:
            return self.materials[name]
        material = ue.load_asset(asset_path) if self.assets.does_asset_exist(asset_path) else None
        if material is None:
            material = self.tools.create_asset(name, f"{ROOT}/Materials", ue.Material, ue.MaterialFactoryNew())
            editor = ue.MaterialEditingLibrary
            if hex_value is None:
                expression = editor.create_material_expression(material, ue.MaterialExpressionVertexColor, -220, 0)
                material.set_editor_property("two_sided", True)
            else:
                expression = editor.create_material_expression(material, ue.MaterialExpressionConstant3Vector, -220, 0)
                expression.set_editor_property("constant", color(hex_value))
            editor.connect_material_property(expression, "", ue.MaterialProperty.MP_BASE_COLOR)
            if glow:
                emissive = editor.create_material_expression(material, ue.MaterialExpressionConstant3Vector, -220, 220)
                hue = color(hex_value)
                emissive.set_editor_property("constant", ue.LinearColor(hue.r * glow, hue.g * glow, hue.b * glow, 1))
                editor.connect_material_property(emissive, "", ue.MaterialProperty.MP_EMISSIVE_COLOR)
            else:
                add_ambient_material_color(material)
            editor.recompile_material(material)
            self.assets.save_loaded_asset(material)
        self.materials[name] = material
        return material

    def spawn(self, actor_class, label, location, rotation=None, folder="Scene"):
        actor = self.actors.spawn_actor_from_class(actor_class, location, rotation or ue.Rotator())
        if actor is None:
            raise RuntimeError(f"Could not place {label}")
        actor.set_actor_label(label)
        actor.set_folder_path(folder)
        return actor

    def prop(self, label, shape, xy, size, tint, z=0, yaw=0, roll=0, collision=True, folder="Scene"):
        actor = self.spawn(ue.StaticMeshActor, label, ground(*xy, z), ue.Rotator(roll=roll, yaw=yaw), folder)
        mesh = actor.static_mesh_component
        mesh.set_static_mesh(self.meshes[shape])
        mesh.set_material(0, tint)
        if not collision:
            mesh.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
        actor.set_actor_scale3d(vec(*size))
        return actor

    def terrain(self):
        step = layout.CELL_SIZE
        width = int(layout.HALF_SIZE * 2 / step) + 1
        positions, normals, uv0, colors, triangles = [], [], [], [], []
        palette = {key: color(value) for key, value in {
            "meadow": "668057", "shade": "3C6451", "trail": "A78C64",
            "paddy": "8D9B51", "water": "659E8B", "boundary": "384D46", "stone": "7D8580",
        }.items()}
        for iy in range(width):
            y = -layout.HALF_SIZE + iy * step
            for ix in range(width):
                x = -layout.HALF_SIZE + ix * step
                z = layout.ground_height(x, y)
                positions.append(vec(x * 100, y * 100, z * 100))
                uv0.append(ue.Vector2D(ix / (width - 1), iy / (width - 1)))
                dx = layout.ground_height(x + 1, y) - layout.ground_height(x - 1, y)
                dy = layout.ground_height(x, y + 1) - layout.ground_height(x, y - 1)
                magnitude = math.sqrt(dx * dx + dy * dy + 4)
                normals.append(vec(-dx / magnitude, -dy / magnitude, 2 / magnitude))
                paddy_radius = math.hypot((x + 11) * 1.05, (y - 17) * 1.4)
                key = "shade" if y < -19 and x > -55 else "meadow"
                if paddy_radius < 42:
                    key = "water" if 2 < paddy_radius % 7 < 4 else "paddy"
                if math.dist((x, y), layout.SHRINE) < 11:
                    key = "stone"
                if layout.path_distance(x, y) < 2.75:
                    key = "trail"
                if max(abs(x), abs(y)) > 116:
                    key = "boundary"
                hue = palette[key]
                light = 0.93 + 0.08 * math.sin(x / 4) * math.cos(y / 6)
                colors.append(ue.LinearColor(hue.r * light, hue.g * light, hue.b * light, 1))
                if ix < width - 1 and iy < width - 1:
                    i = iy * width + ix
                    triangles.extend((ue.IntVector(i, i + 1, i + width + 1),
                                      ue.IntVector(i, i + width + 1, i + width)))
        asset_path = f"{ROOT}/Meshes/SM_Valley"
        if self.assets.does_asset_exist(asset_path):
            mesh = ue.load_asset(asset_path)
        else:
            dynamic = ue.DynamicMesh()
            buffers = ue.GeometryScriptSimpleMeshBuffers(vertices=positions, normals=normals, uv0=uv0,
                                                          vertex_colors=colors, triangles=triangles)
            ue.GeometryScript_MeshEdits.append_buffers_to_mesh(dynamic, buffers)
            options = ue.GeometryScriptCreateNewStaticMeshAssetOptions()
            options.set_editor_property("enable_collision", True)
            options.set_editor_property("collision_mode", ue.CollisionTraceFlag.CTF_USE_COMPLEX_AS_SIMPLE)
            mesh, _ = ue.GeometryScript_NewAssetUtils.create_new_static_mesh_asset_from_mesh(dynamic, asset_path, options)
            if mesh is None:
                raise RuntimeError("Could not build the valley terrain mesh")
            mesh.set_material(0, self.material("M_Valley"))
            configure_terrain_collision(mesh)
            self.assets.save_loaded_asset(mesh)
        actor = self.spawn(ue.StaticMeshActor, "Địa hình thung lũng", vec(), folder="Terrain")
        actor.static_mesh_component.set_static_mesh(mesh)
        actor.static_mesh_component.set_collision_profile_name("BlockAll")

    def building(self, location, yaw, number):
        x, y = location
        folder = "Village"
        wood = self.material("M_Timber", "614635")
        wall = self.material("M_Wall", "BF9A68")
        roof = self.material("M_Tile", "73524A")
        shade = self.material("M_Door", "373637")
        r = math.radians(yaw)

        def part(label, offset, dimensions, tint, roll=0):
            u, v, z = offset
            xy = (x + u * math.cos(r) - v * math.sin(r), y + u * math.sin(r) + v * math.cos(r))
            self.prop(f"Nhà {number} | {label}", "Cube", xy, dimensions, tint, z, yaw, roll, folder=folder)

        part("bệ gỗ", (0, 0, 0.4), (6.3, 4.7, 0.8), wood)
        part("vách", (0, 0, 1.8), (5.8, 4.1, 2.7), wall)
        part("mái trái", (0, -1.25, 3.65), (6.7, 2.95, 0.23), roof, -28)
        part("mái phải", (0, 1.25, 3.65), (6.7, 2.95, 0.23), roof, 28)
        part("cửa", (0.7, -2.07, 1.45), (1.15, 0.08, 1.95), shade)
        part("hiên", (0, -2.38, 0.25), (5.5, 0.75, 0.45), wood)

    def sign(self, text, xy, label):
        actor = self.spawn(ue.TextRenderActor, label, ground(*xy, 2.28), ue.Rotator(yaw=-135), "Wayfinding")
        component = actor.get_component_by_class(ue.TextRenderComponent)
        component.set_text(ue.Text(sign_text(text)))
        component.set_text_render_color(ue.Color(250, 223, 178))
        component.set_horizontal_alignment(ue.HorizTextAligment.EHTA_CENTER)
        component.set_world_size(41)
        self.prop(label + " | cọc", "Cylinder", xy, (0.14, 0.14, 1.65),
                  self.material("M_Timber", "614635"), 0.82, collision=False, folder="Wayfinding")

    def locations(self, classes, keeper_sprite):
        for index, (x, y, yaw) in enumerate(layout.HOUSES, start=1):
            self.building((x, y), yaw, index)
        rock = self.material("M_Stone", "737C75")
        timber = self.material("M_Timber", "614635")
        shrine_tile = self.material("M_ShrineRoof", "47404D")
        sx, sy = layout.SHRINE
        self.prop("Bậc miếu", "Cube", (sx, sy), (7, 6, 0.3), rock, 0.12, folder="Shrine")
        for x in (-2.6, 2.6):
            for y in (-2.3, 2.3):
                self.prop("Cột đá", "Cube", (sx + x, sy + y), (0.6, 0.6, 2.9), rock, 1.6, folder="Shrine")
        for side in (-1, 1):
            self.prop("Mái miếu", "Cube", (sx, sy + side * 1.6), (7.4, 3.65, 0.3),
                      shrine_tile, 3.48, roll=side * 25, folder="Shrine")
        self.prop("Bệ đặt đá", "Cube", layout.SHRINE, (1.3, 1.3, 0.95), rock, 0.7, folder="Shrine")
        stone = self.spawn(classes["Stone"], "Viên đá phát sáng", ground(sx, sy, 1.38),
                           ue.Rotator(pitch=24, yaw=35), "Shrine")
        stone.static_mesh_component.set_static_mesh(self.meshes["Cube"])
        stone.static_mesh_component.set_material(0, self.material("M_LightStone", "A9DEBD", 2.2))
        stone.static_mesh_component.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
        stone.set_actor_scale3d(vec(0.36, 0.36, 0.36))

        keeper = self.spawn(classes["Keeper"], "Người giữ đèn", ground(*layout.KEEPER, 0.03),
                            ue.Rotator(yaw=135), "Village")
        keeper_component = keeper.get_component_by_class(ue.PaperSpriteComponent)
        keeper_component.set_sprite(keeper_sprite)
        keeper_component.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
        self.prop("Cột đèn làng", "Cylinder", layout.LANTERN, (0.32, 0.32, 2.8), timber, 1.4, folder="Village")
        self.prop("Vỏ đèn làng", "Cube", layout.LANTERN, (0.75, 0.75, 0.62),
                  self.material("M_LanternPaper", "D8AF73"), 3.05, folder="Village")
        flame = self.spawn(classes["Flame"], "Ánh đèn làng", ground(*layout.LANTERN, 3.43), folder="Village")
        flame.static_mesh_component.set_static_mesh(self.meshes["Sphere"])
        flame.static_mesh_component.set_material(0, self.material("M_Flame", "FFAC4B", 5))
        flame.static_mesh_component.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
        flame.set_actor_scale3d(vec(0.57, 0.57, 0.42))
        flame.set_editor_property("hidden", True)
        light = self.spawn(classes["Light"], "Đèn làng | ánh vàng", ground(*layout.LANTERN, 3.65), folder="Village")
        light_component = light.get_component_by_class(ue.PointLightComponent)
        light_component.set_mobility(ue.ComponentMobility.MOVABLE)
        light_component.set_light_color(color("FFC685"), False)
        light_component.set_intensity(3500)
        light_component.set_attenuation_radius(900)
        light.set_editor_property("hidden", True)

        self.sign("Làng đầu nguồn", (-82, -58), "Biển làng")
        self.sign("Ruộng bậc thang  /  Đường ven rừng", (-61, -43), "Biển ngã rẽ")
        self.sign("Điểm nhìn thung lũng", layout.LOOKOUT, "Biển điểm nhìn")
        self.sign("Miếu đá", (sx - 6, sy + 2), "Biển miếu")
        self.prop("Phiến đá điểm nhìn", "Cube", (-4, 43), (3.7, 1.8, 0.6), rock, 0.3, folder="Terraces")
        self.spawn(ue.PlayerStart, "Lối vào làng", ground(*layout.SPAWN, 1.05), folder="Village")

    def forest_and_borders(self):
        rng = random.Random(1941)
        bark = self.material("M_Bark", "594D3D")
        crowns = [self.material(f"M_Crown{index}", hue) for index, hue in enumerate(("456451", "536B47", "63805A"))]
        rock = self.material("M_Stone", "737C75")
        for index in range(240):
            x, y = rng.uniform(-118, 118), rng.uniform(-118, 118)
            clear = (layout.KEEPER, layout.SHRINE, layout.SPAWN, layout.LOOKOUT)
            if layout.path_distance(x, y) < 5.2 or any(math.dist((x, y), p) < 17 for p in clear):
                continue
            if y > -23 and -64 < x < 70 and abs(y) < 85:
                continue
            height = rng.uniform(3.4, 7.8)
            self.prop(f"Thân cây {index}", "Cylinder", (x, y), (0.27, 0.27, height * 0.72),
                      bark, height * 0.35, folder="Forest")
            self.prop(f"Tán cây {index}", "Cone", (x, y), (height * 0.54, height * 0.54, height * 0.71),
                      rng.choice(crowns), height * 0.68, yaw=rng.uniform(0, 360), collision=False, folder="Forest")
        for x, y in ((-54, -44), (-8, -58), (29, -59), (68, -13), (77, 33), (-50, 10), (52, 48)):
            self.prop("Đá ven lối", "Sphere", (x, y), (2, 1.3, 0.9), rock, 0.3, folder="Wayfinding")
        for x, y, sx, sy in ((124, 0, 2, 250), (-124, 0, 2, 250), (0, 124, 250, 2), (0, -124, 250, 2)):
            barrier = self.prop("Ranh giới thung lũng", "Cube", (x, y), (sx, sy, 12), rock, 2, folder="Terrain")
            barrier.set_editor_property("hidden", True)

    def lighting(self):
        sun = self.spawn(ue.DirectionalLight, "Nắng cuối chiều", vec(), ue.Rotator(pitch=-32, yaw=-50), "Lighting")
        sunlight = sun.get_component_by_class(ue.DirectionalLightComponent)
        sunlight.set_mobility(ue.ComponentMobility.MOVABLE)
        sunlight.set_intensity(3.2)
        sunlight.set_light_color(color("FFDBAC"), False)
        sunlight.set_editor_property("atmosphere_sun_light", True)
        sky = self.spawn(ue.SkyLight, "Ánh sáng bầu trời", vec(), folder="Lighting")
        sky_component = sky.get_component_by_class(ue.SkyLightComponent)
        sky_component.set_mobility(ue.ComponentMobility.MOVABLE)
        sky_component.set_intensity(1.1)
        sky_component.set_editor_property("real_time_capture", True)
        self.spawn(ue.SkyAtmosphere, "Bầu trời", vec(), folder="Lighting")
        fog = self.spawn(ue.ExponentialHeightFog, "Sương thung lũng", vec(), folder="Lighting")
        fog_component = fog.get_component_by_class(ue.ExponentialHeightFogComponent)
        fog_component.set_fog_density(0.012)
        fog_component.set_fog_height_falloff(0.17)
        fog_component.set_start_distance(1350)

    def open_generated_map(self):
        if not self.levels.load_level(MAP):
            raise RuntimeError(f"Could not load {MAP}")
        current = [actor for actor in self.actors.get_all_level_actors()
                   if not isinstance(actor, ue.WorldSettings)]
        if any(actor.actor_has_tag("DenDanLoiReady") for actor in current):
            return True
        if current:
            raise RuntimeError(f"The existing {MAP} has actors. Move it before generating a fresh level.")
        return False

    def build(self, classes, keeper_sprite, map_exists):
        if not map_exists and not self.levels.new_level(MAP):
            raise RuntimeError(f"Could not create {MAP}")
        self.terrain()
        self.locations(classes, keeper_sprite)
        self.forest_and_borders()
        self.lighting()
        marker = self.spawn(ue.TargetPoint, "Mốc bản đồ Đèn dẫn lối", vec(), folder="Terrain")
        marker.set_editor_property("tags", [ue.Name("DenDanLoiReady")])
        if not self.levels.save_current_level():
            raise RuntimeError(f"Could not save {MAP}")
