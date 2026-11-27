"""Generate the editable gameplay graphs using UE's Blueprint editor APIs."""

import math

import unreal as ue

from exploration_layout import LOOKOUT
from exploration_world import ROOT, ground, vec

FOLDER = f"{ROOT}/Blueprints"
BLUEPRINTS = ue.BlueprintEditorLibrary
ENGINE = "/Script/Engine."
MATH = ENGINE + "KismetMathLibrary."
GAMEPLAY = ENGINE + "GameplayStatics."
CAMERA_PITCH = -15
CAMERA_YAW = 45
MOVE_VECTORS = {
    "W": "(X=0.707107,Y=0.707107,Z=0)",
    "S": "(X=-0.707107,Y=-0.707107,Z=0)",
    "A": "(X=0.707107,Y=-0.707107,Z=0)",
    "D": "(X=-0.707107,Y=0.707107,Z=0)",
}
COMPASS = (
    "southwest", "south", "southeast",
    "west", None, "east",
    "northwest", "north", "northeast",
)

QUEST = {
    "start": "Gặp người giữ đèn trong làng.",
    "search": "Tìm viên đá phát sáng ở miếu ven rừng.",
    "return": "Đem viên đá về cho người giữ đèn.",
    "done": "Hoàn tất — đèn làng đã sáng.",
    "request": "Qua ruộng hoặc men bìa rừng đến miếu. Tìm giúp bà viên đá sáng nhé.",
    "hint": "Hai con đường đều đến miếu. Hãy nhìn theo biển ở ngã rẽ.",
    "found": "Đã nhặt viên đá phát sáng.",
    "thanks": "Đèn lại sáng rồi. Từ nay người về muộn sẽ thấy đường xuống làng.",
}


def class_path(blueprint):
    return blueprint.generated_class().get_path_name()


def camera_offset(distance):
    pitch, yaw = math.radians(CAMERA_PITCH), math.radians(CAMERA_YAW)
    return vec(-distance * math.cos(pitch) * math.cos(yaw),
               -distance * math.cos(pitch) * math.sin(yaw), -distance * math.sin(pitch))


def vector_literal(vector):
    return f"(X={vector.x:.6f},Y={vector.y:.6f},Z={vector.z:.6f})"


def create_blueprint(name, parent):
    factory = ue.BlueprintFactory()
    factory.set_editor_property("parent_class", parent)
    blueprint = ue.AssetToolsHelpers.get_asset_tools().create_asset(name, FOLDER, ue.Blueprint, factory)
    if blueprint is None:
        raise RuntimeError(f"Could not create {name}")
    return blueprint


def compile_blueprint(blueprint):
    BLUEPRINTS.compile_blueprint(blueprint)
    for unreal_graph in BLUEPRINTS.list_graphs(blueprint):
        graph = ue.BlueprintGraphEditor.get_graph_editor(unreal_graph)
        invalid = graph.list_nodes_with_errors()
        if invalid:
            details = [str(node.get_editor_property("error_msg")) for node in invalid]
            raise RuntimeError(f"{blueprint.get_name()} has Blueprint errors: {details}")


class Graph:
    def __init__(self, blueprint, name=None, *, editor=None):
        self.blueprint = blueprint
        self.name = name or "EventGraph"
        self.editor = editor or (ue.BlueprintGraphEditor.create_and_edit_function_graph(blueprint, name) if name
                                 else ue.BlueprintGraphEditor.get_graph_editor(BLUEPRINTS.find_event_graph(blueprint)))
        self.index = 0

    def place(self, node):
        if node is None:
            raise RuntimeError(f"Could not create node in {self.blueprint.get_name()}.{self.name}")
        node.set_node_pos(ue.IntPoint(350 + (self.index // 4) * 330, (self.index % 4) * 200))
        self.index += 1
        return node

    def function(self, path, /, **inputs):
        node = self.editor.add_call_function_node(path)
        if node is None:
            raise RuntimeError(f"Could not resolve Blueprint function {path}")
        self.place(node)
        for name, value in inputs.items():
            self.assign(self.pin(node, name), value)
        return node

    def value(self, path, /, **inputs):
        return self.pin(self.function(path, **inputs), "ReturnValue", output=True)

    def execute(self, previous, node):
        self.assign(node.find_execute_pin(), previous)
        return node.find_then_pin()

    def branch(self, previous, condition):
        node = self.place(self.editor.add_branch_node())
        self.assign(node.find_execute_pin(), previous)
        self.assign(BLUEPRINTS.find_condition_pin(node), condition)
        return node.find_then_pin(), BLUEPRINTS.find_else_pin(node)

    def entry(self):
        return self.editor.find_graph_entry_pin()

    def event(self, member_name, y=0):
        location = ue.IntPoint(0, y)
        node = self.editor.find_event_node(member_name)
        if node is None:
            node = BLUEPRINTS.add_event_override(self.blueprint, member_name, location)
        if node is None:
            raise RuntimeError(f"Cannot add {member_name} to {self.blueprint.get_name()}")
        node.set_node_pos(location)
        return node.find_then_pin()

    def local(self, name, **inputs):
        return self.function(name, **inputs)

    def get_var(self, name, class_name=""):
        node = self.place(self.editor.add_get_member_variable_node(name, class_name))
        return self.pin(node, name, output=True)

    def set_var(self, previous, name, value):
        node = self.place(self.editor.add_set_member_variable_node(name))
        self.assign(self.pin(node, name), value)
        return self.execute(previous, node)

    def member(self, name, kind, default=""):
        pin_type = BLUEPRINTS.get_basic_type_by_name(kind)
        if not self.editor.add_member_variable(name, pin_type, default):
            raise RuntimeError(f"Could not add Blueprint variable {name}")

    def object_member(self, name, cls):
        if not self.editor.add_member_variable(name, BLUEPRINTS.get_object_reference_type(cls.static_class())):
            raise RuntimeError(f"Could not add Blueprint reference {name}")

    def pin(self, node, name, output=False):
        if not output and name == "self":
            pin = BLUEPRINTS.find_self_pin(node)
        else:
            pin = node.find_output_pin(name) if output else node.find_input_pin(name)
        if not pin.is_valid():
            available = [str(item.get_pin_name()) for item in BLUEPRINTS.list_all_pins(node)]
            raise RuntimeError(f"Missing pin {name} on {node.get_node_title()}; pins: {available}")
        return pin

    def assign(self, destination, value):
        if isinstance(value, ue.BlueprintGraphPin):
            if not value.try_create_connection(destination):
                raise RuntimeError(f"Could not link {value.get_pin_name()} to {destination.get_pin_name()}")
        elif not destination.set_pin_value(str(value)):
            raise RuntimeError(f"Could not set {destination.get_pin_name()} to {value!r}")

    def input(self, key, pressed=False):
        controller = self.value(GAMEPLAY + "GetPlayerController", PlayerIndex=0)
        name = "WasInputKeyJustPressed" if pressed else "IsInputKeyDown"
        return self.value(ENGINE + f"PlayerController.{name}", self=controller, Key=key)


def add_camera(blueprint):
    subobjects = ue.get_engine_subsystem(ue.SubobjectDataSubsystem)
    library = ue.SubobjectDataBlueprintFunctionLibrary
    handles = subobjects.k2_gather_subobject_data_for_blueprint(blueprint)
    by_class = {}
    for handle in handles:
        instance = library.get_associated_object(library.get_data(handle))
        if instance is not None:
            by_class[instance.get_class().get_name()] = (handle, instance)
    capsule_handle, _ = by_class["CapsuleComponent"]

    arguments = ue.AddNewSubobjectParams(parent_handle=capsule_handle, new_class=ue.CameraComponent,
                                         blueprint_context=blueprint)
    handle, failure = subobjects.add_new_subobject(arguments)
    camera = library.get_associated_object(library.get_data(handle))
    if camera is None:
        raise RuntimeError(str(failure))
    if not subobjects.rename_subobject(handle, ue.Text("ExpeditionCamera")):
        raise RuntimeError("Could not name the exploration camera")
    camera.set_editor_property("relative_location", camera_offset(2350))
    camera.set_editor_property("relative_rotation", ue.Rotator(pitch=CAMERA_PITCH, yaw=CAMERA_YAW))
    camera.set_editor_property("absolute_rotation", True)
    camera.set_editor_property("field_of_view", 43.0)


def build_sprite_animation(anim, clips):
    sprite_pin = anim.get_var("Sprite", "/Script/Paper2D.PaperCharacter")

    def set_clip(previous, clip):
        node = anim.function("/Script/Paper2D.PaperFlipbookComponent.SetFlipbook",
                             self=sprite_pin, NewFlipbook=clips[clip].get_path_name())
        return anim.execute(previous, node)

    def key_value(key):
        return anim.value(MATH + "SelectInt", A=1, B=0, bPickA=anim.input(key))

    horizontal = anim.value(MATH + "Subtract_IntInt", A=key_value("D"), B=key_value("A"))
    vertical = anim.value(MATH + "Subtract_IntInt", A=key_value("W"), B=key_value("S"))
    # Convert the signed screen axes to the 3 × 3 compass table above.
    column = anim.value(MATH + "Add_IntInt", A=horizontal, B=1)
    row = anim.value(MATH + "Add_IntInt", A=vertical, B=1)
    row_start = anim.value(MATH + "Multiply_IntInt", A=row, B=3)
    index = anim.value(MATH + "Add_IntInt", A=row_start, B=column)
    variable = "DirectionIndex"
    if not anim.editor.add_local_variable(variable, BLUEPRINTS.get_basic_type_by_name("int"), "4"):
        raise RuntimeError(f"Could not declare {variable}")
    setter = anim.place(anim.editor.add_set_local_variable_node(variable))
    anim.assign(anim.pin(setter, variable), index)
    fallback = anim.execute(anim.entry(), setter)
    getter = anim.place(anim.editor.add_get_local_variable_node(variable))
    direction_index = anim.pin(getter, variable, output=True)

    for direction_number, direction in enumerate(COMPASS):
        if direction is None:
            continue
        matches = anim.value(MATH + "EqualEqual_IntInt", A=direction_index, B=direction_number)
        active, fallback = anim.branch(fallback, matches)
        set_clip(anim.set_var(active, "LastDirection", direction), f"Walk_{direction}")
    last_direction = anim.get_var("LastDirection")
    for direction in COMPASS:
        if direction in (None, "south"):
            continue
        matches = anim.value(ENGINE + "KismetStringLibrary.EqualEqual_StrStr",
                             A=last_direction, B=direction)
        active, fallback = anim.branch(fallback, matches)
        set_clip(active, f"Idle_{direction}")
    set_clip(fallback, "Idle_south")


def player_blueprint(clips):
    blueprint = create_blueprint("BP_Hiker", ue.PaperCharacter)
    add_camera(blueprint)
    compile_blueprint(blueprint)
    event_graph = Graph(blueprint)
    event_graph.member("LastDirection", "string", "south")
    compile_blueprint(blueprint)
    movement = Graph(blueprint, "MoveAlongScreenAxes")
    run = movement.entry()
    for key, direction in MOVE_VECTORS.items():
        strength = movement.value(MATH + "SelectFloat", A=1, B=0, bPickA=movement.input(key))
        node = movement.function(ENGINE + "Pawn.AddMovementInput", WorldDirection=direction, ScaleValue=strength)
        run = movement.execute(run, node)

    build_sprite_animation(Graph(blueprint, "UpdateSpriteAnimation"), clips)

    camera = Graph(blueprint, "UpdateCameraDistance")
    position = camera.value(ENGINE + "Actor.K2_GetActorLocation")
    distance = camera.value(MATH + "Vector_Distance", V1=position, V2=vector_literal(ground(*LOOKOUT, 0.9)))
    blend = camera.value(MATH + "MapRangeClamped", Value=distance, InRangeA=1450, InRangeB=360,
                         OutRangeA=0, OutRangeB=1)
    offset = camera.value(MATH + "VLerp", A=vector_literal(camera_offset(2350)),
                          B=vector_literal(camera_offset(32000)), Alpha=blend)
    camera.execute(camera.entry(), camera.function(ENGINE + "SceneComponent.K2_SetRelativeLocation",
                                                  self=camera.get_var("ExpeditionCamera"), NewLocation=offset))
    compile_blueprint(blueprint)
    events = Graph(blueprint)
    tick = events.event("ReceiveTick")
    moved = events.execute(tick, events.local("MoveAlongScreenAxes"))
    animated = events.execute(moved, events.local("UpdateSpriteAnimation"))
    events.execute(animated, events.local("UpdateCameraDistance"))
    compile_blueprint(blueprint)
    player = ue.get_default_object(blueprint.generated_class())
    player.set_editor_property("use_controller_rotation_yaw", False)
    motion = player.get_editor_property("character_movement")
    motion.set_editor_property("orient_rotation_to_movement", False)
    motion.set_editor_property("max_walk_speed", 230.0)
    motion.set_editor_property("max_step_height", 42.0)
    sprite = player.get_editor_property("sprite")
    sprite.set_editor_property("relative_rotation", ue.Rotator(yaw=135))
    capsule_half_height = player.get_editor_property("capsule_component").get_unscaled_capsule_half_height()
    sprite.set_editor_property("relative_location", vec(0, 0, 2 - capsule_half_height))
    sprite.set_collision_enabled(ue.CollisionEnabled.NO_COLLISION)
    sprite.set_flipbook(clips["Idle_south"])
    return blueprint


def hud_blueprint(targets):
    blueprint = create_blueprint("BP_ExpeditionHUD", ue.HUD)
    event_graph = Graph(blueprint)
    for flag in ("QuestAccepted", "HasStone", "QuestCompleted"):
        event_graph.member(flag, "bool", "false")
    event_graph.member("Dialogue", "string")
    event_graph.member("DialogueEndTime", "real", "0")
    for kind in targets:
        event_graph.object_member(kind + "Actor", ue.Actor)
    compile_blueprint(blueprint)

    cache = Graph(blueprint, "FindQuestTargets")
    previous = cache.entry()
    for kind, target_blueprint in targets.items():
        query = cache.function(GAMEPLAY + "GetActorOfClass", ActorClass=class_path(target_blueprint))
        found = cache.execute(previous, query)
        previous = cache.set_var(found, kind + "Actor", cache.pin(query, "ReturnValue", output=True))

    nearby = Graph(blueprint, "IsWithinReach")
    target = nearby.editor.add_graph_input_parameter("Target", BLUEPRINTS.get_object_reference_type(ue.Actor.static_class()))
    result = nearby.editor.add_graph_output_parameter("InReach", BLUEPRINTS.get_basic_type_by_name("bool"))
    pawn = nearby.value(GAMEPLAY + "GetPlayerPawn", PlayerIndex=0)
    distance = nearby.value(ENGINE + "Actor.GetDistanceTo", self=pawn, OtherActor=target)
    in_reach = nearby.value(MATH + "Less_DoubleDouble", A=distance, B=285)
    target_valid = nearby.value(ENGINE + "KismetSystemLibrary.IsValid", Object=target)
    nearby.assign(nearby.pin(result, "InReach"), nearby.value(MATH + "BooleanAND", A=target_valid, B=in_reach))
    nearby.execute(nearby.entry(), result)

    say = Graph(blueprint, "ShowDialogue")
    message = say.editor.add_graph_input_parameter("Message", BLUEPRINTS.get_basic_type_by_name("string"))
    deadline = say.value(MATH + "Add_DoubleDouble", A=say.value(GAMEPLAY + "GetTimeSeconds"), B=7.5)
    written = say.set_var(say.entry(), "Dialogue", message)
    say.set_var(written, "DialogueEndTime", deadline)
    compile_blueprint(blueprint)

    interact = Graph(blueprint, "InteractWithTarget")
    target = interact.editor.add_graph_input_parameter("Target", BLUEPRINTS.get_object_reference_type(ue.Actor.static_class()))
    is_stone = interact.editor.add_graph_input_parameter("IsStone", BLUEPRINTS.get_basic_type_by_name("bool"))
    check = interact.local("IsWithinReach", Target=target)
    checked = interact.execute(interact.entry(), check)
    within_reach, _ = interact.branch(checked, interact.pin(check, "InReach", output=True))
    collect, converse = interact.branch(within_reach, is_stone)

    def hide(previous, target_pin, hidden):
        node = interact.function(ENGINE + "Actor.SetActorHiddenInGame", self=target_pin, bNewHidden=hidden)
        return interact.execute(previous, node)

    _, collect = interact.branch(collect, interact.get_var("HasStone"))
    marked = interact.set_var(collect, "HasStone", "true")
    collected = hide(marked, target, "true")
    interact.execute(collected, interact.local("ShowDialogue", Message=QUEST["found"]))

    already_done, converse = interact.branch(converse, interact.get_var("QuestCompleted"))
    interact.execute(already_done, interact.local("ShowDialogue", Message=QUEST["thanks"]))
    finish, request = interact.branch(converse, interact.get_var("HasStone"))
    accepted = interact.set_var(finish, "QuestAccepted", "true")
    finished = interact.set_var(accepted, "QuestCompleted", "true")
    lit = hide(finished, interact.get_var("FlameActor"), "false")
    lit = hide(lit, interact.get_var("LightActor"), "false")
    interact.execute(lit, interact.local("ShowDialogue", Message=QUEST["thanks"]))
    remind, request = interact.branch(request, interact.get_var("QuestAccepted"))
    interact.execute(remind, interact.local("ShowDialogue", Message=QUEST["hint"]))
    accepted = interact.set_var(request, "QuestAccepted", "true")
    interact.execute(accepted, interact.local("ShowDialogue", Message=QUEST["request"]))
    compile_blueprint(blueprint)

    poll = Graph(blueprint, "CheckInteractionInput")
    pressed, _ = poll.branch(poll.entry(), poll.input("E", pressed=True))
    talked = poll.execute(pressed, poll.local("InteractWithTarget", Target=poll.get_var("KeeperActor"),
                                             IsStone="false"))
    poll.execute(talked, poll.local("InteractWithTarget", Target=poll.get_var("StoneActor"), IsStone="true"))

    hud = Graph(blueprint, "DrawExpeditionStatus")

    def text(previous, content, y, heading=False):
        tint = "(R=1,G=0.73,B=0.39,A=1)" if heading else "(R=1,G=0.96,B=0.87,A=1)"
        node = hud.function(ENGINE + "HUD.DrawText", Text=content, TextColor=tint, ScreenX=36, ScreenY=y,
                            Scale=1.3 if heading else 1.05)
        return hud.execute(previous, node)

    def panel(previous, y, height, width=540):
        node = hud.function(ENGINE + "HUD.DrawRect", RectColor="(R=0.017,G=0.030,B=0.029,A=0.88)",
                            ScreenX=24, ScreenY=y, ScreenW=width, ScreenH=height)
        return hud.execute(previous, node)

    def select(flag, on, off):
        return hud.value(MATH + "SelectString", A=on, B=off, bPickA=hud.get_var(flag))

    current_goal = select("QuestAccepted", QUEST["search"], QUEST["start"])
    current_goal = select("HasStone", QUEST["return"], current_goal)
    current_goal = select("QuestCompleted", QUEST["done"], current_goal)
    header = text(panel(hud.entry(), 24, 67), "Đèn dẫn lối", 32, heading=True)
    goal = text(header, current_goal, 59)
    still_display = hud.value(MATH + "Greater_DoubleDouble", A=hud.get_var("DialogueEndTime"),
                              B=hud.value(GAMEPLAY + "GetTimeSeconds"))
    show_dialogue, _ = hud.branch(goal, still_display)
    text(panel(show_dialogue, 139, 31, 610), hud.get_var("Dialogue"), 146)

    prompt = Graph(blueprint, "DrawInteractionPrompt")

    def near(kind, after):
        call = prompt.local("IsWithinReach", Target=prompt.get_var(kind + "Actor"))
        return prompt.branch(prompt.execute(after, call), prompt.pin(call, "InReach", output=True))

    def draw_prompt(previous, message):
        rect = prompt.function(ENGINE + "HUD.DrawRect", RectColor="(R=0.017,G=0.030,B=0.029,A=0.88)",
                               ScreenX=24, ScreenY=102, ScreenW=255, ScreenH=28)
        label = prompt.function(ENGINE + "HUD.DrawText", Text=message, TextColor="(R=1,G=0.85,B=0.55,A=1)",
                                ScreenX=36, ScreenY=108, Scale=1.05)
        prompt.execute(prompt.execute(previous, rect), label)

    by_keeper, otherwise = near("Keeper", prompt.entry())
    draw_prompt(by_keeper, "E  ·  Nói chuyện với người giữ đèn")
    _, otherwise = prompt.branch(otherwise, prompt.get_var("HasStone"))
    by_stone, _ = near("Stone", otherwise)
    draw_prompt(by_stone, "E  ·  Nhặt viên đá phát sáng")
    compile_blueprint(blueprint)

    events = Graph(blueprint)
    start = events.event("ReceiveBeginPlay")
    events.execute(start, events.local("FindQuestTargets"))
    draw = events.event("ReceiveDrawHUD", y=200)
    after_input = events.execute(draw, events.local("CheckInteractionInput"))
    after_status = events.execute(after_input, events.local("DrawExpeditionStatus"))
    events.execute(after_status, events.local("DrawInteractionPrompt"))
    compile_blueprint(blueprint)
    return blueprint


def build_blueprints(clips):
    assets = ue.get_editor_subsystem(ue.EditorAssetSubsystem)
    expected = {key: f"{FOLDER}/BP_{key}" for key in ("Keeper", "Stone", "Flame", "Light")}
    paths = (*expected.values(), f"{FOLDER}/BP_Hiker", f"{FOLDER}/BP_ExpeditionHUD", f"{FOLDER}/BP_ExplorationMode")
    existing = [path for path in paths if assets.does_asset_exist(path)]
    if len(existing) == len(paths):
        return {key: ue.load_asset(path).generated_class() for key, path in expected.items()}
    if existing:
        raise RuntimeError(f"Some Blueprint assets already exist. Back them up before retrying: {existing}")
    targets = {key: create_blueprint(f"BP_{key}", parent) for key, parent in (
        ("Keeper", ue.PaperSpriteActor), ("Stone", ue.StaticMeshActor),
        ("Flame", ue.StaticMeshActor), ("Light", ue.PointLight),
    )}
    for target in targets.values():
        compile_blueprint(target)
    player = player_blueprint(clips)
    hud = hud_blueprint(targets)
    mode = create_blueprint("BP_ExplorationMode", ue.GameModeBase)
    compile_blueprint(mode)
    settings = ue.get_default_object(mode.generated_class())
    settings.set_editor_property("default_pawn_class", player.generated_class())
    settings.set_editor_property("hud_class", hud.generated_class())
    for item in (*targets.values(), player, hud, mode):
        if not assets.save_loaded_asset(item):
            raise RuntimeError(f"Could not save {item.get_name()}")
    return {key: blueprint.generated_class() for key, blueprint in targets.items()}
