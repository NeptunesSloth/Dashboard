"""Command-line tasks (the ``cli`` hands-on item): how a typed command is read, and how a task is graded.

A ``cli`` item gives a device prompt (``R1(config)#``) and ``steps``: each step a list of the accepted full forms
of one command. The learner types one command a line. Everything here is a pure function of the item and the
lines typed: the page never sees the answer, and the shown prompt (``prompts``) is worked out here too.

**Cisco IOS** (the default ``shell``). A line is read the way IOS reads it:

* lower-cased (passwords and secrets keep their case, as on the router), spaces collapsed;
* each keyword expanded by unique prefix against a table of commands for the mode the line is typed in
  (``conf t``, ``int g0/1``, ``sh ip int br``, ``no shut``). An exact keyword wins over a longer one; a prefix
  that fits two keywords is ambiguous and is left as typed (so it matches nothing), as IOS refuses it;
* interface names normalised (``g0/1``, ``gi0/1``, ``gig 0/1`` and ``GigabitEthernet0/1`` are one name);
* in a sub-mode a command the sub-mode does not know is tried as a global one, as IOS does (it then leaves the
  sub-mode).

``exit``, ``end``, ``show …``, ``do show …``, ping / traceroute and saving the configuration are not marked
unless a step asks for one; but ``exit`` and ``end`` still move the mode, so a sub-mode command typed after
``exit`` has left its mode is wrong ("typed in the wrong mode"). Steps come in the order written, except those
named together in ``any_order`` (contiguous runs). A line that is none of the steps makes the answer wrong. A step
that opens a sub-mode may list alternative forms (``interface range g0/1 - 2`` / ``interface range g0/1, g0/2``):
the commands under it are right after any of them.

**Linux** and **Windows** (``shell: linux`` / ``windows``): no keyword table. Spaces are collapsed; Linux keeps
case (``ls -R`` is not ``ls -r``), Windows ignores it. Every accepted form must be listed. Blank lines, comments
and a few read-only commands (``ls``, ``pwd``, ``cls``, ``dir`` …) are not marked.
"""
from __future__ import annotations

import itertools
import re

SHELLS = ("ios", "linux", "windows")
MAX_LINES = 30                    # lines a learner may type for one task
MAX_LINE = 200                    # characters a line

# ---------------------------------------------------------------------------
# interface names
# ---------------------------------------------------------------------------
IF_TYPES = ("gigabitethernet", "fastethernet", "tengigabitethernet", "ethernet", "serial", "loopback", "vlan",
            "port-channel", "tunnel")
_IF_NUM = re.compile(r"^[0-9]+(?:/[0-9]+)*(?:\.[0-9]+)?$")
_IF_ONE = re.compile(r"^([a-z][a-z-]*?)([0-9]+(?:/[0-9]+)*(?:\.[0-9]+)?)$")


def _if_type(word: str) -> str:
    """The interface type a (possibly abbreviated) word names, or "" ("t" is tengig or tunnel: ambiguous)."""
    if word in IF_TYPES:
        return word
    hits = [t for t in IF_TYPES if t.startswith(word)]
    return hits[0] if len(hits) == 1 else ""


def interface(tokens: list[str], i: int) -> tuple[str, int]:
    """Read an interface name at ``tokens[i]`` (``g0/1``, or ``gig 0/1`` over two tokens) -> (name, tokens used).
    The name is the full type in lower case followed by its number: ``gigabitethernet0/1``. ("", 0) if none."""
    if i >= len(tokens):
        return "", 0
    m = _IF_ONE.match(tokens[i])
    if m:
        t = _if_type(m.group(1))
        return (t + m.group(2), 1) if t else ("", 0)
    if re.fullmatch(r"[a-z][a-z-]*", tokens[i]) and i + 1 < len(tokens) and _IF_NUM.match(tokens[i + 1]):
        t = _if_type(tokens[i])
        return (t + tokens[i + 1], 2) if t else ("", 0)
    return "", 0


def _if_range(text: str) -> str:
    """``g0/1 - 4, gi0/6`` -> ``gigabitethernet0/1-4,gigabitethernet0/6`` ("" if a part is not an interface)."""
    out = []
    for part in re.sub(r"\s*([,-])\s*", r"\1", text.strip()).split(","):
        m = re.fullmatch(r"([a-z][a-z-]*?)\s*([0-9]+(?:/[0-9]+)*)(?:-([0-9]+))?", part)
        t = _if_type(m.group(1)) if m else ""
        if not t:
            return ""
        out.append(t + m.group(2) + (f"-{m.group(3)}" if m.group(3) else ""))
    return ",".join(out)


# ---------------------------------------------------------------------------
# the IOS command tables, one per mode. A pattern is keywords and <arguments>; "a|b" is either keyword.
#   <if> an interface  <ifr> an interface range (the rest)  <nh> a next hop (an address or an interface)
#   <w> a word  <c> a word whose case counts (passwords)  <rest> the rest of the line  <ace> an ACL entry
# ---------------------------------------------------------------------------
_EXEC = """
enable
disable
exit
logout
configure terminal
show running-config
show running-config interface <if>
show startup-config
show version
show clock
show history
show users
show flash
show arp
show logging
show ip interface brief
show ip interface
show ip interface <if>
show ip route
show ip route <rest>
show ip protocols
show ip ospf
show ip ospf neighbor
show ip ospf interface
show ip ospf interface brief
show ip ospf interface <if>
show ip ospf database
show ip nat translations
show ip nat statistics
show ip access-lists
show ip access-lists <w>
show ip dhcp binding
show ip dhcp pool
show ip dhcp snooping
show ip ssh
show ip arp
show ipv6 interface brief
show ipv6 route
show access-lists
show access-lists <w>
show interfaces
show interfaces <if>
show interfaces <if> switchport
show interfaces status
show interfaces trunk
show interfaces switchport
show vlan
show vlan brief
show mac address-table
show port-security
show port-security interface <if>
show cdp neighbors
show cdp neighbors detail
show lldp neighbors
show lldp neighbors detail
show spanning-tree
show spanning-tree vlan <w>
show etherchannel summary
show standby
show standby brief
show ntp status
show ntp associations
show controllers <if>
copy running-config startup-config
copy startup-config running-config
write
write memory
write erase
erase startup-config
reload
ping <rest>
traceroute <rest>
telnet <rest>
ssh <rest>
clear counters
clear arp-cache
clear ip nat translation <rest>
clear ip ospf process
clear mac address-table dynamic
clock set <rest>
connect <rest>
debug <rest>
undebug all
terminal length <w>
terminal monitor
dir
more <rest>
"""

_CONFIG = """
end
exit
hostname <w>
enable secret <c>
enable password <c>
service password-encryption
service timestamps <rest>
banner motd <rest>
banner login <rest>
username <w> secret <c>
username <w> password <c>
username <w> privilege <w> secret <c>
username <w> privilege <w> password <c>
ip domain-name <w>
ip domain name <w>
ip domain-lookup
ip domain lookup
ip name-server <rest>
ip default-gateway <w>
ip routing
ip cef
ip route <w> <w> <nh>
ip route <w> <w> <nh> <nh>
ip route <w> <w> <nh> <nh> <w>
ipv6 unicast-routing
ipv6 route <w> <nh>
ipv6 route <w> <nh> <nh>
ip ssh version <w>
ip ssh time-out <w>
ip ssh authentication-retries <w>
ip http server
ip http secure-server
ip dhcp excluded-address <w>
ip dhcp excluded-address <w> <w>
ip dhcp pool <w>
ip dhcp snooping
ip dhcp snooping vlan <w>
ip arp inspection vlan <w>
ip access-list standard|extended <w>
ip nat inside source list <w> interface <if> overload
ip nat inside source list <w> pool <w>
ip nat inside source list <w> pool <w> overload
ip nat inside source static <w> <w>
ip nat inside source static tcp|udp <w> <w> <w> <w>
ip nat pool <w> <w> <w> netmask <w>
ip nat pool <w> <w> <w> prefix-length <w>
access-list <w> permit|deny <ace>
access-list <w> remark <rest>
interface <if>
interface range <ifr>
router ospf|eigrp|bgp <w>
router rip
line vty|console|aux <w>
line vty <w> <w>
vlan <w>
crypto key generate rsa
crypto key generate rsa modulus <w>
crypto key generate rsa general-keys modulus <w>
crypto key zeroize rsa
spanning-tree mode pvst|rapid-pvst|mst
spanning-tree vlan <w> root primary|secondary
spanning-tree vlan <w> priority <w>
spanning-tree portfast default
spanning-tree portfast bpduguard default
spanning-tree portfast edge default
spanning-tree portfast edge bpduguard default
spanning-tree loopguard default
vtp mode server|client|transparent|off
vtp domain <w>
vtp version <w>
ntp server <w>
ntp master
ntp master <w>
logging host <w>
logging trap <w>
logging buffered <rest>
logging <w>
snmp-server community <c> ro|rw
snmp-server community <c> ro|rw <w>
snmp-server location <rest>
snmp-server contact <rest>
snmp-server host <rest>
cdp run
lldp run
errdisable recovery cause <w>
errdisable recovery interval <w>
login block-for <w> attempts <w> within <w>
security passwords min-length <w>
clock timezone <rest>
default interface <if>
aaa new-model
mac address-table static <rest>
do <exec>
no <self>
"""

_IF = """
exit
end
shutdown
description <rest>
ip address <w> <w>
ip address <w> <w> secondary
ip address dhcp
ip address
ip helper-address <w>
ip nat inside|outside
ip access-group <w> in|out
ip ospf <w> area <w>
ip ospf cost <w>
ip ospf priority <w>
ip ospf network point-to-point|broadcast
ip ospf hello-interval <w>
ip ospf dead-interval <w>
ip dhcp snooping trust
ip dhcp snooping limit rate <w>
ip arp inspection trust
ip proxy-arp
ip mtu <w>
ipv6 address <w>
ipv6 address <w> eui-64|link-local
ipv6 address autoconfig
ipv6 address dhcp
ipv6 enable
ipv6 ospf <w> area <w>
switchport
switchport mode access|trunk
switchport mode dynamic desirable|auto
switchport access vlan <w>
switchport voice vlan <w>
switchport trunk encapsulation dot1q|isl|negotiate
switchport trunk native vlan <w>
switchport trunk allowed vlan <w>
switchport trunk allowed vlan add|remove|except <w>
switchport trunk allowed vlan all|none
switchport nonegotiate
switchport port-security
switchport port-security maximum <w>
switchport port-security violation protect|restrict|shutdown
switchport port-security mac-address sticky
switchport port-security mac-address sticky <w>
switchport port-security mac-address <w>
switchport port-security aging time <w>
spanning-tree portfast
spanning-tree portfast trunk
spanning-tree portfast disable
spanning-tree portfast edge
spanning-tree portfast edge trunk
spanning-tree bpduguard enable|disable
spanning-tree guard root|loop|none
spanning-tree cost <w>
spanning-tree port-priority <w>
spanning-tree vlan <w> cost|port-priority <w>
channel-group <w> mode active|passive|on|desirable|auto
duplex full|half|auto
speed 10|100|1000|auto
encapsulation dot1q <w>
encapsulation dot1q <w> native
bandwidth <w>
delay <w>
mtu <w>
standby <w> ip <w>
standby <w> priority <w>
standby <w> preempt
standby version <w>
cdp enable
lldp transmit|receive
storm-control <rest>
power inline <rest>
do <exec>
no <self>
"""

_ROUTER = """
exit
end
network <w>
network <w> <w>
network <w> <w> area <w>
router-id <w>
passive-interface default
passive-interface <if>
default-information originate
default-information originate always
auto-cost reference-bandwidth <w>
maximum-paths <w>
distance <w>
log-adjacency-changes
version <w>
auto-summary
redistribute static|connected
redistribute static|connected subnets
do <exec>
no <self>
"""

_LINE = """
exit
end
password <c>
login
login local
transport input ssh|telnet|all|none
transport input ssh telnet
transport input telnet ssh
transport output <rest>
exec-timeout <w>
exec-timeout <w> <w>
logging synchronous
access-class <w> in|out
privilege level <w>
history size <w>
do <exec>
no <self>
"""

_VLAN = """
exit
end
name <w>
state active|suspend
do <exec>
no <self>
"""

_DHCP = """
exit
end
network <w> <w>
default-router <w>
default-router <w> <w>
dns-server <rest>
domain-name <w>
lease <rest>
do <exec>
no <self>
"""

_NACL = """
exit
end
permit|deny <ace>
<w> permit|deny <ace>
remark <rest>
do <exec>
no <self>
"""

# keywords inside an ACL entry, expanded by prefix like the rest (addresses, wildcards and ports are left as typed)
_ACE = ("tcp", "udp", "ip", "icmp", "ospf", "eigrp", "gre", "esp", "ahp", "any", "host", "eq", "neq", "gt", "lt", "range",
        "established", "log", "log-input", "echo", "echo-reply", "unreachable", "time-exceeded")


class _Node:
    __slots__ = ("kw", "arg", "end")

    def __init__(self):
        self.kw: dict[str, _Node] = {}
        self.arg: tuple[str, _Node] | None = None
        self.end = False


def _build(src: str) -> _Node:
    root = _Node()
    for line in src.strip().splitlines():
        words = line.split()
        for combo in itertools.product(*[w.split("|") if not w.startswith("<") else [w] for w in words]):
            node = root
            for w in combo:
                if w.startswith("<"):
                    kind = w[1:-1]
                    if node.arg is None:
                        node.arg = (kind, _Node())
                    elif node.arg[0] != kind:
                        raise ValueError(f"two argument kinds at one place: {line}")
                    node = node.arg[1]
                else:
                    node = node.kw.setdefault(w, _Node())
            node.end = True
    return root


TABLES = {"exec": _build(_EXEC), "config": _build(_CONFIG), "if": _build(_IF), "router": _build(_ROUTER),
          "line": _build(_LINE), "vlan": _build(_VLAN), "dhcp": _build(_DHCP), "nacl": _build(_NACL)}

# the modes (and what the prompt shows for each), and the table a mode reads commands with
PROMPTS = {"user": ">", "priv": "#", "config": "(config)#", "if": "(config-if)#", "subif": "(config-subif)#",
           "range": "(config-if-range)#", "router": "(config-router)#", "line": "(config-line)#", "vlan": "(config-vlan)#",
           "dhcp": "(dhcp-config)#", "std-nacl": "(config-std-nacl)#", "ext-nacl": "(config-ext-nacl)#"}
_TABLE_OF = {"user": "exec", "priv": "exec", "config": "config", "if": "if", "subif": "if", "range": "if", "router": "router",
             "line": "line", "vlan": "vlan", "dhcp": "dhcp", "std-nacl": "nacl", "ext-nacl": "nacl"}
MODE_NAMES = {"config": "global configuration mode", "if": "interface configuration mode", "subif": "subinterface configuration mode",
              "range": "interface range configuration mode", "router": "router configuration mode", "line": "line configuration mode",
              "vlan": "VLAN configuration mode", "dhcp": "DHCP pool configuration mode", "std-nacl": "named ACL configuration mode",
              "ext-nacl": "named ACL configuration mode", "user": "user EXEC mode", "priv": "privileged EXEC mode"}
_SUBMODES = ("if", "router", "line", "vlan", "dhcp", "std-nacl")      # one mode per sub-mode table
_PROMPT = re.compile(r"^([A-Za-z][\w.-]*)(\((?:config(?:-[a-z-]+)?|dhcp-config)\))?([#>])$")


def parse_prompt(prompt: str) -> tuple[str, str] | None:
    """``R1(config-if)#`` -> ("R1", "if"); None when it is not an IOS prompt this module knows."""
    m = _PROMPT.match(str(prompt or "").strip())
    if not m:
        return None
    tail = (m.group(2) or "") + m.group(3)
    mode = next((k for k, v in PROMPTS.items() if v == tail), None)
    return (m.group(1), mode) if mode else None


# ---------------------------------------------------------------------------
# reading one IOS line
# ---------------------------------------------------------------------------
def _tokens(line: str) -> list[str]:
    s = " ".join(str(line or "").split())
    s = re.sub(r"\s*,\s*", ",", s)                       # vlan lists: "10, 20" is "10,20"
    s = re.sub(r"(?<=\d)\s*-\s*(?=\d)", "-", s)           # and "10 - 20", "g0/1 - 4" are ranges
    return s.split(" ") if s else []


def _keyword(node: _Node, tok: str) -> tuple[str | None, bool]:
    """(the keyword ``tok`` stands for at this node, ambiguous?). An exact keyword wins over a longer one."""
    if tok in node.kw:
        return tok, False
    hits = [k for k in node.kw if k.startswith(tok)]
    if len(hits) == 1:
        return hits[0], False
    return None, len(hits) > 1


def _ace(raw: list[str]) -> list[str]:
    out = []
    for t in raw:
        low = t.lower()
        if re.fullmatch(r"[a-z][a-z-]*", low) and low not in _ACE:
            hits = [k for k in _ACE if k.startswith(low)]
            low = hits[0] if len(hits) == 1 else low
        out.append(low)
    return out


def _walk(table: str, raw: list[str], loose: bool = False) -> tuple[list[str], bool]:
    """Read tokens against one mode's table -> (normalised words, complete?). ``loose``: after ``no`` a command may
    stop early (``no ip address``)."""
    node, out, i = TABLES[table], [], 0
    low = [t.lower() for t in raw]
    while i < len(raw):
        tok = low[i]
        kw, ambiguous = _keyword(node, tok) if node.kw else (None, False)
        if kw:
            out.append(kw)
            if kw == "do" and node is TABLES[table] and table != "exec":
                rest, ok = _walk("exec", raw[i + 1:])
                return out + rest, ok and bool(rest)
            node = node.kw[kw]
            if kw == "no" and node.kw == {} and node.arg and node.arg[0] == "self":
                rest, ok = _walk(table, raw[i + 1:], loose=True)
                return out + rest, ok and bool(rest)
            i += 1
            continue
        if ambiguous or node.arg is None:
            return out + low[i:], False
        kind, nxt = node.arg
        if kind == "if":
            name, used = interface(low, i)
            if not used:
                return out + low[i:], False
            out.append(name)
            i += used
        elif kind == "nh":
            name, used = interface(low, i) if re.match(r"[a-z]", tok) else ("", 0)
            out.append(name or tok)
            i += used or 1
        elif kind == "c":
            out.append(raw[i])                             # a password keeps its case
            i += 1
        elif kind == "w":
            out.append(tok)
            i += 1
        elif kind == "ifr":
            name = _if_range(" ".join(low[i:]))
            return (out + [name], True) if name else (out + low[i:], False)
        elif kind == "rest":
            return out + low[i:], True
        elif kind == "ace":
            return out + _ace(raw[i:]), True
        elif kind in ("exec", "self"):                     # (only ever after "do" / "no", handled above)
            return out + low[i:], False
        node = nxt
    return out, node.end or (loose and bool(out))


def read(line: str, mode: str) -> dict:
    """Read one line typed in ``mode`` -> {text: the normalised line, ok: every word was understood,
    where: "sub" (a command of the mode's own table), "global" (a global command typed in a sub-mode),
    "exec" or "" (not understood)}."""
    raw = _tokens(line)
    if not raw:
        return {"text": "", "ok": True, "where": ""}
    table = _TABLE_OF.get(mode, "config")
    words, ok = _walk(table, raw)
    if ok:
        return {"text": " ".join(words), "ok": True, "where": "exec" if table == "exec" else "sub" if table != "config" else "global"}
    if table not in ("config", "exec"):
        g_words, g_ok = _walk("config", raw)
        if g_ok:
            return {"text": " ".join(g_words), "ok": True, "where": "global"}
    if table != "exec":
        # show, ping or write typed in a configuration mode without "do": IOS refuses them, and they change nothing
        e_words, e_ok = _walk("exec", raw)
        if e_ok and _quiet_ios(" ".join(e_words)):
            return {"text": " ".join(e_words), "ok": True, "where": "exec"}
    return {"text": " ".join(words), "ok": False, "where": ""}


def _enters(text: str) -> str | None:
    """The mode a global command puts IOS in, if it is one that opens a sub-mode."""
    w = text.split()
    if not w:
        return None
    if w[0] == "interface" and len(w) > 1:
        return "range" if w[1] == "range" else "subif" if "." in w[1] else "if"
    if w[0] == "router":
        return "router"
    if w[0] == "line":
        return "line"
    if w[0] == "vlan":
        return "vlan"
    if w[:3] == ["ip", "dhcp", "pool"]:
        return "dhcp"
    if w[:2] == ["ip", "access-list"] and len(w) > 2:
        return "std-nacl" if w[2] == "standard" else "ext-nacl"
    return None


class Session:
    """A running IOS session: the mode, the sub-mode's opening command (``ctx``) and the hostname."""

    def __init__(self, prompt: str):
        host, mode = parse_prompt(prompt) or ("Router", "priv")
        self.host, self.mode, self.ctx = host, mode, ""

    def prompt(self) -> str:
        return self.host + PROMPTS[self.mode]

    def copy(self) -> Session:
        s = Session.__new__(Session)
        s.host, s.mode, s.ctx = self.host, self.mode, self.ctx
        return s

    def feed(self, line: str) -> dict:
        """Read a line in the current mode, then move the mode as IOS would. -> read() plus ``mode`` and ``ctx``
        (where the line was typed: the mode, and the command that opened it)."""
        info = read(line, self.mode)
        info.update(mode=self.mode, ctx=self.ctx)
        text, where = info["text"], info["where"]
        if not info["ok"] or not text:
            return info
        w = text.split()
        if self.mode in ("user", "priv"):
            if w == ["enable"]:
                self.mode = "priv"
            elif w == ["disable"]:
                self.mode = "user"
            elif w == ["configure", "terminal"] and self.mode == "priv":
                self.mode, self.ctx = "config", ""
            return info
        if w[0] == "do":
            return info
        if w == ["end"]:
            self.mode, self.ctx = "priv", ""
        elif w == ["exit"]:
            self.mode, self.ctx = ("config", "") if where == "sub" else ("priv", "")
        elif where == "global":
            new = _enters(text)
            self.mode, self.ctx = (new, text) if new else ("config", "")
            if w[0] == "hostname" and len(w) == 2:
                self.host = str(line).split()[-1][:40]
        return info


def prompts(prompt: str, lines: list[str], shell: str = "ios") -> list[str]:
    """The prompt shown before each line, and after the last one (len(lines) + 1 prompts)."""
    if shell != "ios":
        return [prompt] * (len(lines) + 1)
    s = Session(prompt)
    out = [s.prompt()]
    for ln in lines:
        s.feed(ln)
        out.append(s.prompt())
    return out


# ---------------------------------------------------------------------------
# Linux and Windows: exact forms, spaces collapsed
# ---------------------------------------------------------------------------
_QUIET = {"linux": {"ls", "ls -l", "ls -la", "ls -al", "pwd", "whoami", "id", "clear", "history"},
          "windows": {"cls", "dir", "whoami", "hostname", "ver"}}


def plain(line: str, shell: str) -> str:
    s = " ".join(str(line or "").split())
    return s.lower() if shell == "windows" else s


def _quiet_plain(text: str, shell: str) -> bool:
    if not text:
        return True
    if shell == "linux":
        return text.startswith("#") or text in _QUIET["linux"] or text.startswith("man ")
    return text.startswith(("rem ", "::")) or text == "rem" or text in _QUIET["windows"] or text.startswith("help ")


def _quiet_ios(text: str) -> bool:
    """Lines that are not marked unless a step asks for them: leaving a mode, looking, testing and saving."""
    if not text or text.startswith("!"):
        return True
    w = text.split()
    if w[0] == "do":
        w = w[1:]
    if not w:
        return False
    return (w[0] in ("exit", "end", "show", "ping", "traceroute")
            or w in (["write"], ["write", "memory"], ["copy", "running-config", "startup-config"]))


# ---------------------------------------------------------------------------
# the steps of an item, as the grader reads them
# ---------------------------------------------------------------------------
def step_forms(item: dict) -> list[list[str]]:
    """Each step as a list of its forms (a step may be written as one string)."""
    return [[s] if isinstance(s, str) else [str(x) for x in s] for s in item.get("steps") or []]


def groups(item: dict) -> list[list[int]]:
    return [sorted(int(i) for i in g) for g in item.get("any_order") or []]


def plan(item: dict) -> list[dict]:
    """Each step read as the grader reads it: {forms: normalised forms, show: the first form as written, ctx: the
    command that opened the sub-mode it is typed in ("" outside one; as its first form reads), ctxs: that command as
    any of its step's forms reads (``interface range g0/1 - 2`` / ``interface range g0/1, g0/2``), mode, sub: a
    command of a sub-mode (so the mode it is typed in matters), ok: every form understood, bad: the forms that were
    not, moves: it enters or leaves a mode, lands: the modes its forms leave IOS in}."""
    shell = item.get("shell", "ios")
    steps = step_forms(item)
    out = []
    if shell != "ios":
        for forms in steps:
            out.append({"forms": {plain(f, shell) for f in forms}, "show": forms[0], "ctx": "", "ctxs": {""}, "mode": "",
                        "sub": False, "ok": True, "bad": [], "moves": False, "lands": {""}})
        return out
    s = Session(item.get("prompt", ""))
    ctxs = {""}                                  # the opening command of the sub-mode, as any of its forms reads
    for forms in steps:
        before = s
        afters = [before.copy() for _ in forms]
        reads = [a.feed(f) for a, f in zip(afters, forms)]
        s = afters[0]                            # the session goes on as the first form leaves it
        moves = any((a.mode, a.ctx) != (before.mode, before.ctx) for a in afters)
        out.append({"forms": {r["text"] for r in reads}, "show": forms[0], "ctx": before.ctx, "ctxs": ctxs, "mode": before.mode,
                    "sub": reads[0]["where"] == "sub" and bool(before.ctx), "ok": all(r["ok"] for r in reads),
                    "bad": [f for f, r in zip(forms, reads) if not r["ok"]], "moves": moves, "lands": {a.mode for a in afters}})
        if moves:
            ctxs = {a.ctx for a in afters}
    return out


def problems(item: dict) -> list[str]:
    """What is wrong with a cli item's commands (empty when every form is understood). For the validator."""
    errs = []
    shell = item.get("shell", "ios")
    if shell == "ios" and not parse_prompt(item.get("prompt", "")):
        return [f"prompt {item.get('prompt')!r} is not an IOS prompt (R1#, R1(config)#, SW1(config-if)# …)"]
    steps = plan(item)
    for n, st in enumerate(steps):
        for f in st["bad"]:
            errs.append(f"step {n}: {f!r} is not a command the IOS table knows in {MODE_NAMES.get(st['mode'], st['mode'])}")
        if len(st["forms"]) != len(step_forms(item)[n]):
            errs.append(f"step {n}: two of its forms read as the same command")
        if len(st["lands"]) > 1:
            errs.append(f"step {n}: its forms leave IOS in different modes ({', '.join(sorted(st['lands']))})")
    for g in groups(item):
        if shell == "ios" and any(steps[i]["moves"] for i in g if i < len(steps)):
            errs.append(f"any_order {g}: a step that enters or leaves a mode cannot change places")
    return errs


# ---------------------------------------------------------------------------
# grading
# ---------------------------------------------------------------------------
def grade(item: dict, typed: list[str]) -> dict:
    """Grade the lines typed for a cli item -> {correct, steps: [{n, ok, expected, given, why, where}], typed: [{n,
    status, step, prompt, line, note}]}. ``why`` / ``status``: "missing", "order" (typed, but out of order), "mode"
    (typed in the wrong mode), "extra" (not part of the task), "quiet" (not marked), "ok". ``prompt`` is the prompt
    the line was typed at, ``line`` the line as typed."""
    shell = item.get("shell", "ios")
    steps = plan(item)
    n = len(steps)
    block = list(range(n))                     # the first step of the any_order run each step is in
    for g in groups(item):
        for i in g:
            if 0 <= i < n:
                block[i] = g[0]
    members = {b: [i for i in range(n) if block[i] == b] for b in set(block)}
    lines = [str(x)[:MAX_LINE] for x in (typed or [])[:MAX_LINES]]
    sess = Session(item.get("prompt", "")) if shell == "ios" else None
    read_lines = []
    for ln in lines:
        if sess:
            pr = sess.prompt()
            info = sess.feed(ln)
            # a line this mode does not know may be a sub-mode command typed in the wrong place: read it there too
            alts = set() if info["ok"] else {r["text"] for r in (read(ln, m) for m in _SUBMODES) if r["ok"]}
            read_lines.append({"text": info["text"], "quiet": _quiet_ios(info["text"]), "ctx": info["ctx"], "mode": info["mode"],
                               "prompt": pr, "alts": alts})
        else:
            text = plain(ln, shell)
            read_lines.append({"text": text, "quiet": _quiet_plain(text, shell), "ctx": "", "mode": "", "prompt": item.get("prompt", ""),
                               "alts": set()})
    got: list[int | None] = [None] * n         # the typed line that answers each step
    late = [False] * n
    status = []
    p = 0                                       # the first step not yet answered, in order

    def advance():
        nonlocal p
        while p < n and all(got[i] is not None for i in members[block[p]]):
            p = max(members[block[p]]) + 1

    for k, rl in enumerate(read_lines):
        text = rl["text"]
        if not text:
            status.append({"n": k, "status": "quiet", "step": None})
            continue
        fits = lambda i: text in steps[i]["forms"] or bool(rl["alts"] & steps[i]["forms"])      # noqa: E731
        here = [i for i in (members[block[p]] if p < n else []) if got[i] is None]
        hit = next((i for i in here if fits(i)), None)
        ahead = None if hit is not None else next((i for i in range(p, n) if got[i] is None and fits(i)), None)
        if hit is None and ahead is None and rl["quiet"]:
            status.append({"n": k, "status": "quiet", "step": None})
            continue
        if hit is None and ahead is not None:
            hit, p = ahead, block[ahead]        # the steps passed over are missing (unless they come later, out of order)
        if hit is not None:
            got[hit] = k
            status.append({"n": k, "status": "ok", "step": hit})
            advance()
            continue
        back = next((i for i in range(n) if got[i] is None and fits(i)), None)
        if back is not None:
            got[back], late[back] = k, True
            status.append({"n": k, "status": "order", "step": back})
            continue
        status.append({"n": k, "status": "extra", "step": None})
    out_steps = []
    for i, st in enumerate(steps):
        k = got[i]
        why = "missing" if k is None else "order" if late[i] else ""
        if not why and shell == "ios" and (read_lines[k]["text"] not in st["forms"]
                                           or (st["sub"] and read_lines[k]["ctx"] not in st["ctxs"])):
            why = "mode"
            status[k]["status"] = "mode"
        out_steps.append({"n": i, "ok": not why, "expected": st["show"], "given": lines[k] if k is not None else "", "why": why,
                          "where": st["ctx"]})
    for s, rl, ln in zip(status, read_lines, lines):
        s["prompt"], s["line"] = rl["prompt"], ln
        if s["status"] == "mode":
            st = steps[s["step"]]
            was = f"under {rl['ctx']}" if rl["ctx"] else f"in {MODE_NAMES.get(rl['mode'], rl['mode'])}"
            want = f"under {st['ctx']}" if st["ctx"] else f"in {MODE_NAMES.get(st['mode'], st['mode'])}"
            s["note"] = f"typed {was}: it belongs {want}"
        elif s["status"] == "order":
            s["note"] = "out of order"
        elif s["status"] == "extra":
            s["note"] = "not part of this task" if rl["text"] else ""
        elif s["status"] == "ok":
            s["note"] = f"step {s['step'] + 1}"
        else:
            s["note"] = "not marked"
    correct = all(s["ok"] for s in out_steps) and not any(s["status"] in ("extra", "order", "mode") for s in status)
    return {"correct": correct, "steps": out_steps, "typed": status}
