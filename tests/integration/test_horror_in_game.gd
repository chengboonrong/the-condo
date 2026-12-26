extends TestCase
## Phase 2 in the real scene: debug keys, the silhouette against the real camera, the intercom beat.

var sounds: Array[StringName] = []


func _main() -> Node3D:
	var main: Node3D = load("res://scenes/main.tscn").instantiate()
	tree.root.add_child(main)
	main.player.input_enabled = true  # past the start card: time only runs while playing
	await tree.physics_frame
	await tree.physics_frame
	return main


func _frames(n: int) -> void:
	for i in n:
		await tree.physics_frame


func _on_sound(id: StringName, _pos: Vector3, _db: float) -> void:
	sounds.append(id)


## The still figure in the hallway, under its downlight alone: the player at the spawn faces north, where the
## partition wall hides it. Collects sound ids in `sounds` until _end_still.
func _stage_still(main: Node3D) -> Dictionary:
	WorldState.set_light(&"living", false)
	WorldState.set_light(&"hallway", true)
	main.player.global_position = ApartmentLayout.SPAWN
	main.player.set_look(0.0)
	await _frames(2)
	EventBus.sound_requested.connect(_on_sound)
	return main.runtime.scheduler.start(&"silhouette", {"anchor": &"still_hallway", "ignore_act": true})


func _end_still(main: Node3D) -> void:
	EventBus.sound_requested.disconnect(_on_sound)
	main.queue_free()


func test_debug_keys_fire_events() -> bool:
	var main := await _main()
	var rt: HorrorRuntime = main.runtime
	eq(rt.debug_trigger(0)["state"], EventScheduler.State.RUNNING, "F5 knocks")
	eq(rt.debug_trigger(1)["state"], EventScheduler.State.RUNNING, "F6 flickers the living room light")
	eq(rt.debug_trigger(2)["reason"], "no_door_out_of_reach", "F7: the living room has no door to slam")
	eq(rt.debug_trigger(3)["reason"], "busy:knock_wall", "F8 waits for the knock (same audio channel)")
	await _frames(150)
	eq(rt.scheduler.running.size(), 0, "both finished")
	eq(WorldState.event_history.size(), 2, "and were recorded")
	main.queue_free()
	return true


func test_silhouette_behind_then_seen() -> bool:
	var main := await _main()
	var player: PlayerController = main.player
	var rt: HorrorRuntime = main.runtime
	player.global_position = Vector3(4.0, 0, 3.25)
	player.set_look(PI / 2)  # facing west, the hallway behind
	await _frames(2)
	var run := rt.debug_trigger(4)
	eq(run["state"], EventScheduler.State.RUNNING, "F9 places the silhouette behind the player")
	var fig: Silhouette = main.find_children("*", "Silhouette", false, false)[0]
	await _frames(30)
	check(fig.visible, "it stays while the player looks away")
	var to: Vector3 = run["position"] - player.global_position
	player.set_look(atan2(-to.x, -to.z))
	await _frames(40)
	eq(run["state"], EventScheduler.State.COMPLETED, "turning round to it ends the event")
	await _frames(40)
	check(not fig.visible, "and it has faded")
	main.queue_free()
	return true


func test_cut_short_flicker_shows_the_real_light() -> bool:
	var main := await _main()
	var rt: HorrorRuntime = main.runtime
	var run := rt.debug_trigger(1)  # living room
	await _frames(20)
	rt.scheduler.cancel(run)
	await _frames(2)
	var lights := main.find_children("*", "", true, false).filter(func(n: Node) -> bool: return n is RoomLight and n.room_id == &"living")
	var light: RoomLight = lights[0]
	check(light.visible and is_equal_approx(light.light_energy, light.base_energy), "the light is back as WorldState says (visible %s, energy %.2f of %.2f)" % [light.visible, light.light_energy, light.base_energy])
	main.queue_free()
	return true


func test_visibility_follows_the_window_shape() -> bool:
	var main := await _main()
	var stage: GameStage = main.runtime.ctx.stage
	main.player.global_position = ApartmentLayout.SPAWN
	main.player.set_look(0.0)  # facing north
	await tree.physics_frame
	var side := Vector3(-sin(PI / 4), 0, -cos(PI / 4))  # 45° to the left
	var point: Vector3 = main.player.camera.global_position + side * 3.0
	eq(tree.root.size, Vector2i(1600, 900), "tests run in the game's 16:9 window")
	check(stage.can_see(point), "45° off centre is on screen in a 16:9 window (about 107° across)")
	tree.root.size = Vector2i(900, 900)
	check(not stage.can_see(point), "but not in a square one (75° across)")
	tree.root.size = Vector2i(1600, 900)
	main.queue_free()
	return true


func test_silhouette_never_appears_in_view_when_looking_down() -> bool:
	var main := await _main()
	var player: PlayerController = main.player
	player.global_position = Vector3(4, 0, 8)
	player.set_look(5.76, -0.6)  # the head is above the frame, the body is on screen
	await _frames(3)
	var rt: HorrorRuntime = main.runtime
	var run := rt.scheduler.start(&"silhouette", {"anchor": &"sil_living_balcony", "ignore_act": true})
	eq(run["reason"], "no_hidden_anchor", "it does not appear where its body can be seen")
	main.queue_free()
	return true


func test_a_still_figure_is_silent_and_stays_while_watched() -> bool:
	var main := await _main()
	var run: Dictionary = await _stage_still(main)
	eq(run["state"], EventScheduler.State.RUNNING, "staged")
	var fig: Silhouette = main.silhouette
	var to_player: Vector3 = main.player.global_position - fig.global_position
	check(Vector3(to_player.x, 0, to_player.z).dot(fig.global_basis.z) < 0.0, "its back to the player")
	main.player.global_position = Vector3(3.6, 0, 3.25)
	main.player.set_look(-PI / 2)  # down the hallway, east
	await _frames(60)
	check(run.get("seen", false), "a second in view counts as a sighting")
	check(fig.visible, "it stays while watched")
	near(fig._material.albedo_color.a, 0.95, 0.001, "and does not fade")
	check(not sounds.has(&"stinger"), "silent: no stinger")
	main.player.set_look(PI / 2)  # look away, west
	await _frames(20)
	check(not fig.visible, "gone once the player looks away")
	_end_still(main)
	return true


func test_a_still_figure_walked_up_to_fades_silently() -> bool:
	var main := await _main()
	var run: Dictionary = await _stage_still(main)
	main.player.global_position = Vector3(5.0, 0, 3.25)  # 1.8 m, inside VANISH_DISTANCE
	main.player.set_look(-PI / 2)
	await _frames(40)
	check(not main.silhouette.visible, "it fades instead of standing in the player's face")
	check(not sounds.has(&"stinger"), "silently")
	check(run.get("seen", false), "walking up to it counts as a sighting")
	_end_still(main)
	return true


func test_an_unwatched_still_figure_leaves_unseen() -> bool:
	var main := await _main()
	var run: Dictionary = await _stage_still(main)  # the player never turns
	await _frames(int(5.0 * 60))  # 5 s into the 8 s wait (a 4 s wait would be over by now)
	check(main.silhouette.visible, "still there after 5 s")
	eq(run["state"], EventScheduler.State.RUNNING, "and the run goes on")
	await _frames(int(SilhouetteEvent.STILL_WAIT * 60) + 30 - int(5.0 * 60))
	check(not main.silhouette.visible, "gone after its wait")
	eq(run["state"], EventScheduler.State.COMPLETED, "the run ends")
	check(not run.get("seen", false), "without a sighting")
	_end_still(main)
	return true


func test_time_stands_still_while_paused() -> bool:
	var main := await _main()
	main.player.input_enabled = false  # Esc, the start card or a lost pointer lock
	var t := WorldState.time
	await _frames(30)
	eq(WorldState.time, t, "no simulation time passes while paused")
	main.hud.show_inspect("Note", "Text")
	await _frames(30)
	check(WorldState.time > t, "but it does while the player reads")
	main.queue_free()
	return true


func test_intercom_beat() -> bool:
	var main := await _main()
	var rt: HorrorRuntime = main.runtime
	main.hud.started.emit()
	await _frames(2)
	check(not rt.scheduler.is_running(&"phone_ring"), "first the player gets ready for bed")
	EventBus.object_interacted.emit(&"sink")
	EventBus.object_interacted.emit(&"bed")
	await _frames(255)  # a quarter of a second into the first ring
	check(rt.scheduler.is_running(&"phone_ring"), "the intercom rings once they lie down")
	var audio: AudioDirector = main.audio
	var ringing := func(p: AudioStreamPlayer3D) -> bool: return p.playing and p.stream == AudioDirector.SOUNDS[&"intercom_ring"]
	check(audio._pool.any(ringing), "he picks up mid-ring")
	EventBus.object_interacted.emit(&"intercom")
	await _frames(2)
	check(not rt.scheduler.is_running(&"phone_ring"), "answering stops it")
	check(not audio._pool.any(ringing), "the ring clears for Rosnah's first line")
	await _frames(660)  # 8 s pause, then a 1.6 s knock (history records it when it ends)
	var knocks := WorldState.event_history.filter(func(e: Dictionary) -> bool: return e["id"] == &"knock_wall")
	eq(knocks.size(), 1, "then the knocks start")
	eq(knocks[0]["room"] if not knocks.is_empty() else &"", &"bedroom", "from the bedroom wall")
	main.queue_free()
	return true


func test_director_runs_in_game_within_budget() -> bool:
	var main := await _main()
	var rt: HorrorRuntime = main.runtime
	WorldState.set_act(WorldState.Act.IMPOSSIBLE)
	await _frames(60 * 90)  # 90 s of play standing at the spawn point
	check(not rt.director.decisions.is_empty(), "the director picks events in game")
	check(WorldState.entity_state != &"dormant", "the entity is awake in act 3")
	check(rt.director.max_eval_usec < 2000, "a decision takes under 2 ms (max %d µs)" % rt.director.max_eval_usec)
	var overlay: DebugOverlay = main.find_children("*", "DebugOverlay", false, false)[0]
	overlay.visible = true  # F3
	await tree.process_frame
	await tree.process_frame  # process_frame fires before _process
	var text: String = overlay._label.text
	check(text.contains("director tension") and text.contains("last pick"), "F3 shows the director's last pick and its scores")
	print("    director in game: %d picks in 90 s, eval last %d µs, max %d µs (headless)" % [
		rt.director.decisions.size(), rt.director.last_eval_usec, rt.director.max_eval_usec])
	main.queue_free()
	return true


func test_feet_break_the_light_under_the_front_door() -> bool:
	var main := await _main()
	var decor: Decor = main.builder.decor
	var whole: Node3D = decor.get_node("door_leak")
	var feet: Node3D = decor.get_node("door_leak_feet")
	check(whole.visible and not feet.visible, "door shut: the whole strip of light")
	EventBus.door_feet_requested.emit(true)
	check(feet.visible and not whole.visible, "someone outside: two gaps in it")
	WorldState.set_door(&"main_door", true, &"player")
	check(not feet.visible and not whole.visible, "door open: no strip at all")
	WorldState.set_door(&"main_door", false, &"player")
	check(feet.visible and not whole.visible, "shut again while they are there: the gaps")
	EventBus.door_feet_requested.emit(false)
	check(whole.visible and not feet.visible, "gone: the whole strip again")
	main.queue_free()
	return true


## Puts the player at stand, looking from its eyes at point (as test_interaction_reach does).
func _look_at(player: PlayerController, stand: Vector3, point: Vector3) -> void:
	player.global_position = stand
	var to := point - (stand + Vector3.UP * 1.62)
	player.set_look(atan2(-to.x, -to.z), atan2(to.y, Vector2(to.x, to.z).length()))


func _press(main: Node3D, action: StringName) -> void:
	var ev := InputEventAction.new()
	ev.action = action
	ev.pressed = true
	main.get_viewport().push_input(ev)


func test_the_peephole_shows_the_corridor() -> bool:
	var main := await _main()
	var player: PlayerController = main.player
	var hole: Peephole = main.builder.doors[&"main_door"].get_node("peephole")
	check(absf(hole.global_position.x - 1.5) < 0.03 and absf(hole.global_position.y - 1.565) < 0.03 and hole.global_position.z < 9.93,
		"on the door's inside face, at 1.55 m")
	_look_at(player, Vector3(1.5, 0, 9.0), hole.global_position)
	await _frames(3)
	eq(player.interaction.target, hole, "the peephole is what the player looks at")
	eq(hole.get_prompt(), "Look through the peephole", "its prompt")
	player.interaction.try_interact()
	await _frames(2)
	var view := main.get_viewport().get_camera_3d()
	check(view == hole.view and view.global_position.z > 9.96, "the view is from the outside of the door")
	check((-view.global_basis.z).dot(Vector3.BACK) > 0.95, "looking into the corridor")
	check(main.hud.is_peeping() and not player.input_enabled, "the player is held at the door")
	var t := WorldState.time
	await _frames(30)
	check(WorldState.time > t, "time keeps running")
	_press(main, &"interact")
	await _frames(3)
	eq(main.get_viewport().get_camera_3d(), player.camera, "E steps back")
	check(player.input_enabled and not main.hud.is_peeping(), "and does not look again on the same press")
	player.interaction.try_interact()
	await _frames(2)
	_press(main, &"pause")
	await _frames(2)
	check(not main.hud.is_peeping() and not main.pause.is_open(), "Esc steps back too, without the menu")
	player.interaction.try_interact()
	await _frames(2)
	WorldState.set_door(&"main_door", true, &"event")
	await _frames(2)
	check(not main.hud.is_peeping(), "the door opening ends the look")
	eq(hole.get_prompt(), "", "nothing to look through while the door is open")
	main.queue_free()
	return true


func test_the_peephole_waits_for_the_door_to_stop_swinging() -> bool:
	var main := await _main()
	var player: PlayerController = main.player
	var door: Door = main.builder.doors[&"main_door"]
	var hole: Peephole = door.get_node("peephole")
	check(hole.get_parent() == door, "the peephole hangs on the front door")
	var shut_at := hole.global_position
	WorldState.set_door(&"main_door", true, &"player")
	for i in 120:
		if not door.is_moving():
			break
		await tree.physics_frame
	check(not door.is_moving(), "the door has finished opening")
	_look_at(player, Vector3(1.5, 0, 8.4), shut_at)  # clear of the swing, at where the peephole is once the door is shut
	WorldState.set_door(&"main_door", false, &"player")
	check(door.is_moving(), "the door swings shut")
	eq(hole.get_prompt(), "", "right after closing, there is nothing to look through")
	var swinging := 0
	for i in 120:
		await tree.physics_frame
		if door.is_moving():
			swinging += 1
			eq(hole.get_prompt(), "", "frame %d: still swinging" % i)
			check(player.interaction.target != hole, "frame %d: the player cannot target the peephole" % i)
		else:
			break
	check(swinging > 10, "the swing takes a while (%d frames)" % swinging)
	await _frames(2)
	eq(hole.get_prompt(), "Look through the peephole", "once the door is still it can be used")
	eq(player.interaction.target, hole, "and the player is looking at it")
	main.queue_free()
	return true


## The silhouette is a corridor event, and the peephole looks down the corridor: no part of the figure may stand
## inside the lens (the circle is fov / 2 off the axis), or the director could put a figure in a visitor's view.
func test_no_corridor_figure_stands_in_the_peepholes_lens() -> bool:
	var main := await _main()
	var view: Camera3D = main.builder.doors[&"main_door"].get_node("peephole").view
	var forward := -view.global_basis.z
	var limit := view.fov * 0.5 + 1.0
	var anchors := 0
	for id: StringName in ApartmentLayout.ANCHORS:
		var anchor: Dictionary = ApartmentLayout.ANCHORS[id]
		if anchor["room"] != &"corridor" or anchor["kind"] != "silhouette":
			continue
		anchors += 1
		var nearest := 180.0  # degrees off the axis, over the figure's whole body: 0.3 m around the anchor, 0.1 to 1.7 m up
		for step in 17:
			var height := 0.1 + 0.1 * step
			for k in 33:
				var around := Vector3.ZERO if k == 32 else Vector3(cos(TAU * k / 32.0), 0.0, sin(TAU * k / 32.0)) * 0.3
				var point: Vector3 = anchor["pos"] + around + Vector3.UP * height
				nearest = minf(nearest, rad_to_deg(forward.angle_to(point - view.global_position)))
		check(nearest > limit, "%s: the figure's nearest point is %.1f degrees off the peephole's axis, and the lens ends at %.1f" % [id, nearest, limit - 1.0])
		print("    %s: nearest point %.1f degrees off the peephole's axis (lens rim %.1f)" % [id, nearest, limit - 1.0])
	check(anchors > 0, "the corridor has a silhouette anchor")
	main.queue_free()
	return true


func test_peeking_during_a_visit_does_not_end_it() -> bool:
	var main := await _main()
	main.player.global_position = Vector3(6.5, 0, 8.4)
	await _frames(2)
	var run: Dictionary = main.runtime.scheduler.start(&"visitor", {"ignore_act": true})
	eq(run["state"], EventScheduler.State.RUNNING, "a visit is on")
	var hole: Peephole = main.builder.doors[&"main_door"].get_node("peephole")
	hole.interact(main.player)
	await _frames(3)
	eq(run["state"], EventScheduler.State.RUNNING, "looking through the peephole does not end it")
	main.hud.close_peephole()
	main.queue_free()
	return true
