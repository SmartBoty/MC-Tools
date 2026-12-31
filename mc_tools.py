from system.lib.java import eval_pyjinn_script as eps
from threading import Thread, get_ident
from socket import socket
import json
from queue import Queue
from concurrent.futures import Future
from uuid import uuid4
import sys
from system.lib.minescript import version_info, EventQueue

verinf = version_info()
version = tuple(map(int, verinf.minecraft.split(".")))
if len(version) < 3:
    version += (0,) * (3 - len(version))

version_mappings = {
    "screen_const": {
        ((0,0,0),(26,1,2)): ("",".screen",".setScreen"),
        ((26,2,0),(99,99,99)): (".gui",".gui.screen()",".gui.setScreen")
    },
    "toast_const": {
        ((0,0,0),(26,1,2)): ("getToastManager","SystemToast.multiLine","mc,","ItemStack = JavaClass(\"net.minecraft.world.item.ItemStack\")"),
        ((26,2,0), (99,99,99)): ("toastManager","SystemToast","","ItemStack = JavaClass(\"net.minecraft.world.item.ItemStackTemplate\")")
    }
}

screen_mapping = [v for k,v in version_mappings["screen_const"].items() if k[0] <= version <= k[1]][0]
toast_mapping = [v for k,v in version_mappings["toast_const"].items() if k[0] <= version <= k[1]][0]
_concurrent = {}
_action_queue = Queue()
_snapshot = {}

_bridge = socket()
_bridge.bind(("127.0.0.1", 0))
_bridge.listen(1)
_port = _bridge.getsockname()[1]

_global = eps(
r"""
import pyjinn_json as json
import atexit
BufferedWriter = JavaClass("java.io.BufferedWriter")
OutputStreamWriter = JavaClass("java.io.OutputStreamWriter")
Socket = JavaClass("java.net.Socket")
StandardCharsets = JavaClass("java.nio.charset.StandardCharsets")
BufferedReader = JavaClass("java.io.BufferedReader")
InputStreamReader = JavaClass("java.io.InputStreamReader")
mc = JavaClass("net.minecraft.client.Minecraft").getInstance()
ServerboundContainerClosePacket = JavaClass("net.minecraft.network.protocol.game.ServerboundContainerClosePacket")
BlockPos = JavaClass("net.minecraft.core.BlockPos")
ServerboundUseItemOnPacket = JavaClass("net.minecraft.network.protocol.game.ServerboundUseItemOnPacket")
ServerboundSwingPacket = JavaClass("net.minecraft.network.protocol.game.ServerboundSwingPacket")
Direction = JavaClass("net.minecraft.core.Direction")
InteractionHand = JavaClass("net.minecraft.world.InteractionHand")
HitResult = JavaClass("net.minecraft.world.phys.BlockHitResult")
Vec3 = JavaClass("net.minecraft.world.phys.Vec3")
ServerboundPlayerActionPacket = JavaClass("net.minecraft.network.protocol.game.ServerboundPlayerActionPacket")
Runtime = JavaClass("java.lang.Runtime")
Throwable = JavaClass("java.lang.Throwable")
CrashReport = JavaClass("net.minecraft.CrashReport")
Component = JavaClass("net.minecraft.network.chat.Component")
Thread = JavaClass("java.lang.Thread")
ClientboundSetTimePacket = JavaClass("net.minecraft.network.protocol.game.ClientboundSetTimePacket")
ServerAddress = JavaClass("net.minecraft.client.multiplayer.resolver.ServerAddress")
ServerData = JavaClass("net.minecraft.client.multiplayer.ServerData")
ConnectScreen = JavaClass("net.minecraft.client.gui.screens.ConnectScreen")
TitleScreen = JavaClass("net.minecraft.client.gui.screens.TitleScreen")
JoinMultiplayerScreen = JavaClass("net.minecraft.client.gui.screens.multiplayer.JoinMultiplayerScreen")
System = JavaClass("java.lang.System")
ToastManager = JavaClass("net.minecraft.client.gui.components.toasts.ToastManager")
SystemToast = JavaClass("net.minecraft.client.gui.components.toasts.SystemToast")
ConfirmScreen = JavaClass("net.minecraft.client.gui.screens.ConfirmScreen")
ConfirmLinkScreen = JavaClass("net.minecraft.client.gui.screens.ConfirmLinkScreen")
Util = JavaClass("net.minecraft.util.Util")
URL = JavaClass("java.net.URL")
""" + toast_mapping[3] + r"""
AdvancementToast = JavaClass("net.minecraft.client.gui.components.toasts.AdvancementToast")
AdvancementHolder = JavaClass("net.minecraft.advancements.AdvancementHolder")
DisplayInfo = JavaClass("net.minecraft.advancements.DisplayInfo")
Items = JavaClass("net.minecraft.world.item.Items")
AdvancementType = JavaClass("net.minecraft.advancements.AdvancementType")
Optional = JavaClass("java.util.Optional")
Advancement = JavaClass("net.minecraft.advancements.Advancement")
Map = JavaClass("java.util.Map")
AdvancementRewards = JavaClass("net.minecraft.advancements.AdvancementRewards")
AdvancementRequirements = JavaClass("net.minecraft.advancements.AdvancementRequirements")
Identifier = JavaClass("net.minecraft.resources.Identifier")

bridge = Socket("127.0.0.1", """ + str(_port) + r""")
bridge.setSoTimeout(1)
writer = BufferedWriter(OutputStreamWriter(bridge.getOutputStream(), StandardCharsets.UTF_8))
reader = BufferedReader(InputStreamReader(bridge.getInputStream(), StandardCharsets.UTF_8))
frame_snapshot = {}
sleep_ticks_queue = []
asked_screen_returns = []

screen_ids = 0
screens = {}
def save_screen():
    global screen_ids
    screens[screen_ids] = mc""" + screen_mapping[1] + r"""
    screen_ids += 1
    return screen_ids-1
def garbage_collect_screen(id):
    del screens[id]

interaction_mappings = {
    "up": Direction.UP,
    "down": Direction.DOWN,
    "north": Direction.NORTH,
    "east": Direction.EAST,
    "south": Direction.SOUTH,
    "west": Direction.WEST,
    "main": InteractionHand.MAIN_HAND,
    "off": InteractionHand.OFF_HAND,
}
def packet_use(x,y,z,direction,hand):
    dir = interaction_mappings[direction]
    hand = interaction_mappings[hand]
    hit = HitResult(Vec3(x,y,z), dir, BlockPos(x,y,z), False)
    mc.getConnection().send(ServerboundUseItemOnPacket(hand, hit, 0))
    mc.getConnection().send(ServerboundSwingPacket(hand))
swinging = None
def packet_mine(action,x,y,z,direction,hand):
    global swinging
    dir = interaction_mappings[direction]
    hand = interaction_mappings[hand]
    pos = BlockPos(x,y,z)
    hit = HitResult(Vec3(x,y,z), dir, pos, False)
    if action == "begin":
        swinging = hand
        mc.getConnection().send(ServerboundPlayerActionPacket(ServerboundPlayerActionPacket.Action.START_DESTROY_BLOCK, pos, dir))
    elif action == "end":
        swinging = None
        mc.getConnection().send(ServerboundPlayerActionPacket(ServerboundPlayerActionPacket.Action.STOP_DESTROY_BLOCK, pos, dir))
    else:
        swinging = None
        mc.getConnection().send(ServerboundPlayerActionPacket(ServerboundPlayerActionPacket.Action.ABORT_DESTROY_BLOCK, pos, dir))


def join_server(payload):
    ip, delay = payload["args"]
    should_return = False
    def connect():
        nonlocal should_return
        if delay > 0:
            Thread.sleep(int({delay}*1000))
        ConnectScreen.startConnecting(JoinMultiplayerScreen(TitleScreen()),mc,ServerAddress.parseString(ip),ServerData("Minecraft Server",ip,ServerData.Type.OTHER),False,None)
        should_return = True
    def world(event):
        if event.connected:
            if should_return:
                remove_event_listener(el)
                return_call({"ufcid":payload["ufcid"],"result":None})
            return
        mc.execute(connect)
    el = add_event_listener("world",world)
    mappings["disconnect"]()


chat_scale = 0
def hide_chat():
    global chat_scale
    cs = mc.options.chatScale().get()
    if cs > 0: chat_scale = cs
    mc.options.chatScale().set(0.0)
def show_chat():
    mc.options.chatScale().set(chat_scale)

toast_types = {
    "system":SystemToast.SystemToastId.PERIODIC_NOTIFICATION,
}
def show_toast(title, message):
    mc""" + screen_mapping[0] + r""".""" + toast_mapping[0] + r"""().addToast(""" + toast_mapping[1] + r"""(""" + toast_mapping[2] + r""" toast_types["system"], Component.literal(title), Component.literal(message)))

def show_advancement(message, icon, adv_type):
    mc""" + screen_mapping[0] + r""".""" + toast_mapping[0] + r"""().addToast(AdvancementToast(AdvancementHolder(Identifier.fromNamespaceAndPath("", ""),Advancement(Optional.empty(),Optional.of(DisplayInfo(ItemStack(type(Items).getField(icon).get(type(Items))),Component.literal(message),Component.empty(),Optional.empty(),type(AdvancementType).getField(adv_type).get(type(AdvancementType)),True,False,False)),AdvancementRewards.EMPTY,Map.of(),AdvancementRequirements.EMPTY,False))))

def ask_user_YN_favors_N(payload):
    title, text, yes, no = payload["args"]
    asked_screen_returns.append(mc""" + screen_mapping[1] + r""")
    mc""" + screen_mapping[2] + r"""(ConfirmScreen(lambda result: (return_call({"ufcid":payload["ufcid"],"fail":False,"result":result}), mc""" + screen_mapping[2] + r"""(asked_screen_returns.pop())), Component.literal(title), Component.literal(text), Component.literal(yes), Component.literal(no) ))

def ask_user_open_link(payload):
    title, text, url = payload["args"]
    asked_screen_returns.append(mc""" + screen_mapping[1] + r""")
    text = (text + "§r§l\n\nOpen the following URL?\n§r§9§n§o" + url) if text else "§lOpen the following URL?\n§r§9§n" + url
    mc""" + screen_mapping[2] + r"""(ConfirmLinkScreen(lambda result: (return_call({"ufcid":payload["ufcid"],"fail":False,"result":result}), mc""" + screen_mapping[2] + r"""(asked_screen_returns.pop()), Util.getPlatform().openUri(url) if result else None), Component.literal(title), Component.literal(text), url, Component.literal("No"), False))

class OpCodes:
    CALL = 0
    DELAYED = 1

mappings = {
    "test": lambda *_: print("TESTT!",*_),
    "close": lambda: mc""" + screen_mapping[2] + r"""(None),
    "packet_close": lambda: mc.getConnection().send(ServerboundContainerClosePacket(mc.player.containerMenu.containerId)),
    "save_screen": save_screen,
    "garbage_collect_screen":garbage_collect_screen,
    "restore_screen": lambda id: mc""" + screen_mapping[2] + r"""(screens[id]),
    "packet_use":packet_use,
    "packet_mine":packet_mine,
    "terminate":lambda: Runtime.getRuntime().halt(1),
    "crash": lambda reason: mc.execute(lambda: (mc.delayCrash(CrashReport("Controlled crash from MC-Tools",Throwable(reason))), mc.handleDelayedCrash())),
    "disconnect": lambda: mc.player.connection.getConnection().disconnect(Component.translatable("multiplayer.disconnect.generic")),
    "terminate_connection": lambda: mc.getConnection().close(),
    "show_chat":show_chat,
    "hide_chat":hide_chat,
    "sleep_ticks": lambda payload: sleep_ticks_queue.append([payload["args"][0],payload["ufcid"]]),
    "freeze": lambda time: Thread.sleep(time*1000),
    "join_server":join_server,
    "save_and_quit":lambda keep: mc.disconnect(TitleScreen(), keep),
    "show_toast": show_toast,
    "execute_and_leave": lambda cmd: (execute(cmd), mappings["disconnect"]()),
    "rsrp": lambda: mc.clearDownloadedResourcePacks(),
    "ask_user_YN_favors_N": ask_user_YN_favors_N,
    "ask_user_open_link": ask_user_open_link,
    "show_advancement":show_advancement
}

def return_call(data, hasfailed=False):
    if not hasfailed: data["fail"] = False
    try: writer.write(json.dumps(data)+"\n")
    except Exception as e:
        if not str(e).strip().endswith("Connection reset by peer"): raise e

def handle_instruction(payload):
    if payload["OP"] == OpCodes.CALL: return_call({"ufcid":payload["ufcid"], "result": mappings[payload["func"]](*payload["args"])})
    elif payload["OP"] == OpCodes.DELAYED: mappings[payload["func"]](payload)
    else: raise Exception(f"Unkown OPCODE {payload["OP"]}")

def calculate_frame_snapshot():
    global frame_snapshot
    ttime = frame_snapshot.get("tick_time",0)
    frame_snapshot["tps"] = (1 / ttime) if ttime > 0 else 0
    d = (System.currentTimeMillis() - prev_tps_packet)/1000
    frame_snapshot["tslt"] = d if (d > (frame_snapshot.get("tick_time", 0) * frame_snapshot["tps"] * 1.2)) else frame_snapshot.get("tick_time", 0)
    frame_snapshot["fps"] = mc.getFps()
    return frame_snapshot

def main(_):
    iters = 0
    lines = []
    while True:
        iters += 1
        if iters > 100: log("[MC-Tools] Overloaded! Exiting reader...") ; break
        try:
            if not reader.ready(): break
            line = reader.readLine()
            if line: lines.append(line)
            else: break
        except Exception as e:
            break
    for line in lines:
        payload = json.loads(line)
        try: handle_instruction(payload)
        except Exception as e: return_call({"ufcid":payload["ufcid"],"fail":True,"reason":str(e)},hasfailed=True)
    return_call({"ufcid":"snapshot","fail":False,"snapshot":calculate_frame_snapshot()})
    try: writer.flush()
    except: pass

def tick(_):
    if swinging:
        mc.getConnection().send(ServerboundSwingPacket(swinging))
    for i in range(len(sleep_ticks_queue)):
        item = sleep_ticks_queue[i]
        item[0] -= 1
        if item[0] <= 0:
            sleep_ticks_queue.pop(i)
            return_call({"ufcid":item[1],"result":None,"fail":False})
    try: writer.flush()
    except: pass

prev_tps_packet = System.currentTimeMillis()
def s2c(event):
    global prev_tps_packet
    if isinstance(event.packet, ClientboundSetTimePacket):
        now = System.currentTimeMillis()
        tick_time = (now - prev_tps_packet) / 20000
        frame_snapshot["tick_time"] = tick_time
        prev_tps_packet = now

listeners = [
add_event_listener("render",main),
add_event_listener("tick",tick),
add_event_listener("clientbound_packet", s2c)
]

def atexit_worker():
    for listener in listeners:
        remove_event_listener(listener)
atexit.register(atexit_worker)
""").vars["game"]

_conn, _ = _bridge.accept()
_writer = _conn.makefile(mode="w",encoding="utf-8")
_reader = _conn.makefile(mode="r",encoding="utf-8")

def __reader__():
    while True:
        data = json.loads(_reader.readline())
        if data["fail"]:
            if data["ufcid"] == -1: print("[MC-Tools]",data["reason"],file=sys.stderr)
            else: _concurrent[data["ufcid"]].set_exception(McToolsException(data["reason"]))
        else:
            if data["ufcid"] == -1: pass
            elif data["ufcid"] == "snapshot":
                _snapshot.update(data["snapshot"])
            else: _concurrent.pop(data["ufcid"]).set_result(data)

def __writer__():
    while True:
        ac = _action_queue.get()
        _writer.write(json.dumps(ac)+"\n")
        while _action_queue.qsize() != 0:
            ac = _action_queue.get_nowait()
            _writer.write(json.dumps(ac)+"\n")
        _writer.flush()

Thread(target=__reader__,daemon=True).start()
Thread(target=__writer__,daemon=True).start()

class _OpCodes:
    CALL = 0
    DELAYED = 1

class McToolsException(Exception): pass
class GarbageCollectable:
    garbage_mappings = {
        "screen":"garbage_collect_screen"
    }
    def __init__(self,garbage_type, garbage_id):
        self.garbage_collector = self.garbage_mappings.get(garbage_type, garbage_type)
        self.garbage_id = garbage_id

    def __del__(self):
        noreturn_function_call(self.garbage_collector,self.garbage_id)
class GarbageCollectableScreen(GarbageCollectable):
    def __init__(self, id):
        super().__init__("screen", id)

def new_ufcid() -> str: return f"{get_ident()}@{uuid4()}"

def noreturn_function_call(func:str, *args):
    _action_queue.put_nowait({"ufcid":-1,"OP":_OpCodes.CALL,"func":func,"args":args})

def await_function_call(func:str, *args) -> "Any":
    ufcid = new_ufcid()
    future = Future()
    _concurrent[ufcid] = future
    _action_queue.put_nowait({"ufcid":ufcid,"OP":_OpCodes.CALL,"func":func,"args":args})
    return future.result()["result"]

def delayed_function_call(func:str, *args) -> "Any":
    ufcid = new_ufcid()
    future = Future()
    _concurrent[ufcid] = future
    _action_queue.put_nowait({"ufcid":ufcid,"OP":_OpCodes.DELAYED,"func":func,"args":args})
    return future.result()["result"]



def close():
    """
    Close the currently open screen without sending a packet to the server.
    Ie, using this to close a screen will make the server think you still have it opened.
    """
    noreturn_function_call("close")

def packet_close():
    """
    Close the currently open screen on the server side.
    Ie, using this to close a screen, will make the server think you closed it, but its still open on your client side.
    """
    noreturn_function_call("packet_close")

def save_screen() -> GarbageCollectableScreen:
    """
    Save a screen, to restore later.
    """
    return GarbageCollectableScreen(await_function_call("save_screen"))

def restore_screen(screen:GarbageCollectableScreen):
    """
    Restore a screen on the client, using a saved screen.
    """
    noreturn_function_call("restore_screen",screen.garbage_id)

def packet_use(x:float,y:float,z:float,direction:str="up",hand:str="main"):
    """
    Do a right click on a block on the server side.
    """
    noreturn_function_call("packet_use",x,y,z,direction.lower(),hand.lower())

def packet_mine(action:str,x:float,y:float,z:float,direction:str="up",hand:str="main"):
    """
    Mine a block, on the server side.

    Actions:
    - Begin mining -> "begin"
    - End mining -> "end"
    - Abort mining -> "abort"
    """
    noreturn_function_call("packet_mine",action.lower(),x,y,z,direction.lower(),hand.lower())

def terminate():
    """
    Shut down the entire JVM in an instant.
    Here be dragons! Can corrupt worlds.
    """
    noreturn_function_call("terminate")

def crash(reason:str="Intentional crash"):
    """
    Same as if you were to normally crash, or by holding down F3+C
    """
    noreturn_function_call("crash",reason)

def disconnect():
    """
    "Gracefully" disconnect from the server

    Also exits single player worlds
    """
    noreturn_function_call("disconnect")

def shadow_disconnect():
    """
    Leave only on the server side, by crashing the NETTY channel.

    To the server, it will seem like you disconnected

    Works in single player aswell
    """
    noreturn_function_call("terminate_connection")

def hide_chat():
    """
    Hide the chat
    """
    noreturn_function_call("hide_chat")

def show_chat():
    """
    Show the chat
    """
    noreturn_function_call("show_chat")

def get_tps() -> float:
    """
    An estimate on the tps of the server
    """
    return _snapshot.get("tps", 20)

def get_tick_time() -> float:
    """
    An estimate on the tick time of the server
    """
    return _snapshot.get("tick_time",0.05)

def get_time_since_last_tick() -> float:
    """
    The estimated time since the last tick
    """
    return _snapshot.get("tslt",0)

def get_fps() -> int:
    """
    Returns the current fps of the game
    """
    return _snapshot.get("fps",60)

def sleep_ticks(ticks:int):
    """
    Like `time.sleep`, but with client ticks instead of seconds
    """
    delayed_function_call("sleep_ticks",ticks)

def freeze(time:float):
    """
    Freezes the game for a set amount of time
    Same as R-clicikng the window border
    """
    await_function_call("freeze",time)

def join_server(ip:str, delay:float=0):
    """
    Automatically exits the current server, and joins another
    Note: a positive delay will result in the game freezing for that long. Do not worry, it will not crash
    """
    with EventQueue() as events:
        events.register_world_listener()
        delayed_function_call("join_server",ip,delay)

def show_toast(title:str, message:str):
    """
    Shows an information toast
    """
    noreturn_function_call("show_toast",title,message)

def show_advancement(message:str, type:str="task", icon:str="diamond"):
    """
    Shows an advancement toast!

    `icon` must be the name of a vanilla item, like "diamond" or "dirt"

    `type` can be any of the following:
    - `task` -> Most advancements
    - `goal` -> "Hired help" advancement is a `goal` for example
    - `challenge` -> "How did we get here?" advancement is a `challenge` for example
    """
    noreturn_function_call("show_advancement",message,icon.upper(),type.upper())

def execute_and_leave(cmd:str):
    """
    execute a command, and leave, on the same tick.
    Simply using execute() then disconnect() may end up executing both of them 1 server tick apart
    """
    noreturn_function_call("execute_and_leave",cmd)

def remove_server_resource_pack():
    """
    Removes the server resource pack
    """
    noreturn_function_call("rsrp")

def ask_user_YN(title:str, text:str, yes:str="Yes", no:str="No") -> bool:
    """
    Shows a YES / NO choice screen to the user

    Returns wich button the user pressed (yes = True, no = False)

    Favored option is the `no` option.
    This means that it will be the button on the right side, and pressing escape will trigger that button aswell
    """
    return delayed_function_call("ask_user_YN_favors_N",title,text,yes,no)

def ask_user_open_link(url:str, title:str="", text:str="") -> bool:
    """
    Shows an OPEN LINK choice screen to the user

    Returns wether the user accepted opening the link

    Note: `url` must be prepended with a protocol. I recommend `https://`
    """
    return delayed_function_call("ask_user_open_link",title,text,url)

def game_globals() -> dict:
    """
    Returns a java map (dictionary), whose values and keys are shared between every minescript process running on the same game instance

    Resets when the game restarts
    """
    return _global



terminate_connection = shadow_disconnect

if __name__ == "__main__" and sys.argv[1:]:
    code = "\n".join(sys.argv[1:])
    loc = locals()
    loc["rsrp"] = remove_server_resource_pack
    exec(code,globals=globals(),locals=loc)