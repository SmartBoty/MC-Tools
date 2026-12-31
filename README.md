# MC-Tools

### Python only
### 5.0b11 or above

### `close()`
- Close the currently open screen without sending a packet to the server.
- Ie, using this to close a screen will make the server think you still have it opened.

### `packet_close()`
- Close the currently open screen on the server side.
- Ie, using this to close a screen, will make the server think you closed it, but its still open on your client side.

### `save_screen() -> screen object`
-  Save a screen, to restore later with `restore_screen`

### `restore_screen(screen)`
- Restore a static screen on the client, using a saved screen from `save_screen`

### `packet_use(x:int, y:int, z:int, direction:str="up", hand:str="main")`
- Do a right click on a block on the server side
- `x, y, z`: all integers
- `direction`: up/down or NESW as string (example: "north")
- `hand`: "main" for main hand, "off" for off hand

### `packet_mine(action:str ,x:int, y:int, z:int, direction:str="up", hand:str="main")`
- Mine a block on the server side (not instant!)
- `x, y, z`: all integers
- `direction`: up/down or NESW as string (example: "north")
- `hand`: "main" for main hand, "off" for off hand
- `action`:
  - Begin mining -> `"begin"`
  - End mining -> `"end"`
  - Abort mining -> `"abort"`

### `crash()`
- Performs a graceful crash (saves game before crashing)

### `terminate()`
- Kills the JVM instantly
- Doesnt save anything
- Here be dragons! Can corrupt worlds

### `disconnect()`
- Gracefully disconnects you
- Works in single player

### `shadow_disconnect()`
- Leave only on the server side, by crashing the NETTY channel.
- To the server, it will seem like you disconnected
- Works in single player aswell

### `terminate_connection()`
- Deprecated allias for `shadow_disconnect`

### `hide_chat()`
- Hide the chat
- Excludes the input bar

### `show_chat()`
- Show chat
- Excludes the input bar

### `get_tick_time() -> float`
- Returns an estimate on the servers tick time (the time between two ticks)

### `get_tps() -> float`
- Returns an estimate of the servers TPS (ticks per second)

### `time_since_last_tick()`
- The estimated time since the last server tick

### `execute_and_leave(command:str)`
- Executes a command, and leaves in the same tick
- `command`: the executed command

### `remove_server_rescource_pack()`
- Removes forced server rescource packs

### `join_server(ip:str,delay:float=0.0)`
- Automatically exits the current server, and joins another
- Note: a positive delay will result in the game freezing for that long. Do not worry, it will not crash

### `freeze(_for:float)`
- Freezes the game for a set amount of time
- Same as R-clicikng the window border
- Note: Will pause any and all pyjinn processes for the duration of the freeze

### `get_fps() -> int`
- Returns the fps of the game

### `show_toast(title:str,message:str)`
- Display a toast!

### `show_advancement(message:str, type:str="task", icon:str="diamond")`
- Shows an advancement toast!
- `icon` must be the name of a vanilla item, like "diamond" or "dirt"
- `type` can be any of the following:
  - `task` -> Most advancements
  - `goal` -> "Hired help" advancement is a `goal` for example
  - `challenge` -> "How did we get here?" advancement is a `challenge` for example

### `sleep_ticks(ticks:int)`
- Like `time.sleep`, but with client ticks instead of seconds

### `ask_user_YN(title:str, text:str, yes:str="Yes", no:str="No") -> bool`
- Shows a YES / NO choice screen to the user
- Returns wich button the user pressed (yes = True, no = False)
- Favored option is the `no` option. This means that it will be the button on the right side, and pressing escape will trigger that button aswell

### `ask_user_open_link(url:str, title:str="", text:str="") -> bool`
- Shows an OPEN LINK choice screen to the user
- Returns wether the user accepted opening the link
- Note: `url` must be prepended with a protocol. I recommend `https://`

### `game_globals() -> dict`
- Returns a java map (dictionary), whose values and keys are shared between every minescript process running on the same game instance
- Resets when the game restarts

## Usage:
```py
import mc_tools as mt
```
Note: You can run a function, without having to make a burner script, by appending the function name, and argument when starting the script

Example:
```
\mc_tools 'from minescript import chat' 'chat("bye!")' 'sleep_ticks(30)' 'disconnect()'
# Executes:
from minescript import chat
chat("bye!")
sleep_ticks(30)
disconnect()
```

## MORE TO COME IN THE FUTURE
last updated on 29/12/2026
