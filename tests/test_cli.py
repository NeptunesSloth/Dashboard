"""The command-line tasks (cli.py): how a typed IOS command is read, how the prompt follows the mode, and how a
task is graded (abbreviations, interface names, order, the lines that are not marked, wrong commands, wrong modes),
plus the Linux and Windows shells and every cli item that ships."""
import pytest

from sect_academy import cli, engine, packs


def read(line: str, mode: str = "config") -> str:
    r = cli.read(line, mode)
    return r["text"] if r["ok"] else f"?{r['text']}"


@pytest.mark.parametrize("mode, typed, want", [
    ("priv", "conf t", "configure terminal"),
    ("priv", "sh ip int br", "show ip interface brief"),
    ("priv", "sh run", "show running-config"),
    ("priv", "sh vl br", "show vlan brief"),
    ("priv", "copy run start", "copy running-config startup-config"),
    ("config", "int g0/1", "interface gigabitethernet0/1"),
    ("config", "int ra g0/1 - 4", "interface range gigabitethernet0/1-4"),
    ("config", "ho R2", "hostname r2"),
    ("config", "ip route 0.0.0.0 0.0.0.0 g0/0", "ip route 0.0.0.0 0.0.0.0 gigabitethernet0/0"),
    ("config", "ip nat in so li 1 int g0/0 over", "ip nat inside source list 1 interface gigabitethernet0/0 overload"),
    ("config", "access-list 10 deny host 10.1.1.9", "access-list 10 deny host 10.1.1.9"),
    ("config", "router o 1", "router ospf 1"),
    ("config", "line con 0", "line console 0"),
    ("config", "crypto key gen rsa mod 2048", "crypto key generate rsa modulus 2048"),
    ("if", "ip add 10.1.1.1 255.255.255.0", "ip address 10.1.1.1 255.255.255.0"),
    ("if", "no shut", "no shutdown"),
    ("if", "no sh", "no shutdown"),
    ("if", "sw mo acc", "switchport mode access"),
    ("if", "sw acc vl 20", "switchport access vlan 20"),
    ("if", "sw tr al vl 10, 20", "switchport trunk allowed vlan 10,20"),
    ("if", "sw port-sec viol restr", "switchport port-security violation restrict"),
    ("if", "desc Uplink to Core", "description uplink to core"),
    ("if", "do sh ip int br", "do show ip interface brief"),
    ("router", "net 10.0.12.0 0.0.0.3 a 0", "network 10.0.12.0 0.0.0.3 area 0"),
    ("router", "pass gig 0/1", "passive-interface gigabitethernet0/1"),
    ("line", "tr in ssh", "transport input ssh"),
    ("line", "login local", "login local"),
    ("ext-nacl", "permit tcp any host 10.1.1.10 eq 443", "permit tcp any host 10.1.1.10 eq 443"),
])
def test_ios_keywords_are_expanded_by_unique_prefix(mode, typed, want):
    assert read(typed, mode) == want


@pytest.mark.parametrize("mode, typed, want", [
    # PortFast with the edge keyword (IOS 15.2(4)E and IOS XE write it so), beside the older forms, which still read
    ("if", "span portf edge", "spanning-tree portfast edge"),
    ("if", "spanning-tree portfast edge trunk", "spanning-tree portfast edge trunk"),
    ("if", "span portf", "spanning-tree portfast"),
    ("if", "no span portf edge", "no spanning-tree portfast edge"),
    ("config", "spanning-tree portfast edge default", "spanning-tree portfast edge default"),
    ("config", "span portf edge bpdug def", "spanning-tree portfast edge bpduguard default"),
    ("config", "span portf def", "spanning-tree portfast default"),
    ("config", "span portf bpdug def", "spanning-tree portfast bpduguard default"),
    # static NAT for one port (port forwarding), beside the one-to-one form
    ("config", "ip nat in so static tcp 192.168.50.10 443 203.0.113.10 443",
     "ip nat inside source static tcp 192.168.50.10 443 203.0.113.10 443"),
    ("config", "ip nat inside source static udp 192.168.50.53 53 203.0.113.12 53",
     "ip nat inside source static udp 192.168.50.53 53 203.0.113.12 53"),
    ("config", "ip nat in so stat 192.168.50.10 203.0.113.10", "ip nat inside source static 192.168.50.10 203.0.113.10"),
])
def test_portfast_edge_and_static_port_nat_are_known(mode, typed, want):
    assert read(typed, mode) == want


def test_a_half_typed_static_port_nat_is_not_understood():
    assert read("ip nat inside source static tcp 192.168.50.10 443 203.0.113.10").startswith("?")
    assert read("spanning-tree portfast edge", "config").startswith("?")      # an interface command, not a global one


def test_an_ambiguous_or_unknown_word_is_left_as_typed_and_matches_nothing():
    assert read("con t", "priv") == "?con t"                 # configure or connect: IOS refuses it too
    assert read("s", "if") == "?s"                           # shutdown, speed, switchport, standby ...
    assert read("conf t", "config") == "?conf t"             # not a configuration command
    assert read("ip nat inside", "config") == "?ip nat inside"     # an interface command, half a global one
    assert read("int t0/1", "config").startswith("?")        # tengigabitethernet or tunnel


@pytest.mark.parametrize("typed", ["g0/1", "gi0/1", "gig0/1", "gig 0/1", "GigabitEthernet0/1", "gigabitethernet 0/1", "GI0/1"])
def test_interface_names_are_one_name_however_they_are_written(typed):
    assert read(f"interface {typed}") == "interface gigabitethernet0/1"


@pytest.mark.parametrize("typed, want", [("fa0/5", "fastethernet0/5"), ("f0/5", "fastethernet0/5"), ("se0/0/0", "serial0/0/0"),
                                         ("s0/0/0", "serial0/0/0"), ("lo0", "loopback0"), ("vlan10", "vlan10"), ("vl 10", "vlan10"),
                                         ("po1", "port-channel1"), ("port-channel 1", "port-channel1"), ("te1/1", "tengigabitethernet1/1"),
                                         ("tu0", "tunnel0"), ("e0/0", "ethernet0/0"), ("g0/0.10", "gigabitethernet0/0.10")])
def test_every_interface_type_and_its_short_forms(typed, want):
    assert read(f"int {typed}") == f"interface {want}"


def test_passwords_keep_their_case_and_names_do_not():
    assert read("username Admin secret Cisc0Lab9") == "username admin secret Cisc0Lab9"
    assert read("enable secret S3cret") == "enable secret S3cret"
    assert read("password Vty!Pass", "line") == "password Vty!Pass"


def test_the_prompt_follows_the_mode():
    lines = ["int g0/1", "exit", "router ospf 1", "end", "conf t", "hostname Edge", "line vty 0 4", "vlan 10", "ip dhcp pool LAN",
             "ip access-list extended WEB", "int g0/0.10", "int range g0/1-2", "do show run", "ip route 0.0.0.0 0.0.0.0 g0/0"]
    assert cli.prompts("R1(config)#", lines) == [
        "R1(config)#", "R1(config-if)#", "R1(config)#", "R1(config-router)#", "R1#", "R1(config)#", "Edge(config)#",
        "Edge(config-line)#", "Edge(config-vlan)#", "Edge(dhcp-config)#", "Edge(config-ext-nacl)#", "Edge(config-subif)#",
        "Edge(config-if-range)#", "Edge(config-if-range)#", "Edge(config)#"]
    assert cli.prompts("R1>", ["en", "conf t", "int lo0", "end", "disable"]) == ["R1>", "R1#", "R1(config)#", "R1(config-if)#", "R1#", "R1>"]
    assert cli.prompts("admin@web01:~$", ["ls", "sudo -i"], "linux") == ["admin@web01:~$"] * 3
    assert cli.parse_prompt("SW1(config-if)#") == ("SW1", "if") and cli.parse_prompt("R1(config-foo)#") is None


IF_TASK = {"prompt": "R1(config)#", "steps": [["interface GigabitEthernet0/1"], ["description LAN-USERS"],
                                              ["ip address 192.168.10.1 255.255.255.0"], ["no shutdown"]], "any_order": [[1, 2, 3]]}


def grade(typed, item=IF_TASK):
    r = cli.grade(item, typed)
    return r["correct"], [s["why"] for s in r["steps"]], [t["status"] for t in r["typed"]]


def test_a_task_typed_in_full_or_abbreviated_is_right():
    assert grade(["interface GigabitEthernet0/1", "description LAN-USERS", "ip address 192.168.10.1 255.255.255.0", "no shutdown"])[0]
    assert grade(["int g0/1", "desc lan-users", "ip add 192.168.10.1 255.255.255.0", "no shut"])[0]
    assert grade(["  INT   Gi0/1 ", "no sh", "ip add 192.168.10.1 255.255.255.0", "desc LAN-USERS"])[0]      # any order inside the run


def test_steps_outside_an_any_order_run_must_come_in_order():
    ok, why, status = grade(["ip add 192.168.10.1 255.255.255.0", "int g0/1", "no shut", "desc LAN-USERS"])
    assert not ok and why[2] == "mode" and status[0] == "mode"       # typed before the interface: in global configuration mode
    item = {"prompt": "R1(config)#", "steps": [["hostname R1"], ["ip domain-name lab.local"], ["ip routing"]]}
    ok, why, status = grade(["ip domain-name lab.local", "hostname R1", "ip routing"], item)
    assert not ok and why == ["order", "", ""] and status == ["ok", "order", "ok"]
    assert grade(["hostname R1", "ip domain-name lab.local", "ip routing"], item)[0]


def test_exit_end_show_ping_and_saving_are_not_marked_unless_a_step_asks():
    ok, why, status = grade(["int g0/1", "ip add 192.168.10.1 255.255.255.0", "do sh ip int br", "no shut", "desc LAN-USERS",
                             "end", "sh run", "ping 192.168.10.2", "wr", "copy run start", "", "! a comment"])
    assert ok and status[2] == "quiet" and status[5:] == ["quiet"] * 7
    assert grade(["int g0/1", "ip add 192.168.10.1 255.255.255.0", "sh ip int br", "no shut", "desc LAN-USERS"])[0]   # show without do
    item = {"prompt": "R1(config)#", "steps": [["interface Loopback0"], ["ip address 1.1.1.1 255.255.255.255"], ["end"],
                                              ["copy running-config startup-config", "write memory"]]}
    assert grade(["int lo0", "ip add 1.1.1.1 255.255.255.255", "end", "wr mem"], item)[0]
    ok, why, _ = grade(["int lo0", "ip add 1.1.1.1 255.255.255.255", "end"], item)
    assert not ok and why == ["", "", "", "missing"]                  # a step that asks for saving is not optional


def test_a_wrong_or_extra_command_makes_it_wrong():
    ok, why, status = grade(["int g0/1", "desc LAN-USERS", "ip add 192.168.10.1 255.255.255.128", "no shut"])
    assert not ok and why == ["", "", "missing", ""] and status[2] == "extra"
    ok, why, status = grade(["int g0/1", "desc LAN-USERS", "ip add 192.168.10.1 255.255.255.0", "shutdown", "no shut"])
    assert not ok and why == ["", "", "", ""] and status[3] == "extra"     # every step there, and one line too many
    ok, _, status = grade(["conf t", "int g0/1", "desc LAN-USERS", "ip add 192.168.10.1 255.255.255.0", "no shut"])
    assert not ok and status[0] == "extra"                                 # already in configuration mode
    assert not grade([])[0] and grade([])[1] == ["missing"] * 4


def test_a_sub_mode_command_in_the_wrong_mode_is_wrong():
    r = cli.grade(IF_TASK, ["int g0/1", "exit", "ip add 192.168.10.1 255.255.255.0", "no shut", "desc LAN-USERS"])
    assert not r["correct"] and [s["why"] for s in r["steps"]] == ["", "mode", "mode", "mode"]
    assert r["typed"][2]["note"] == "typed in global configuration mode: it belongs under interface gigabitethernet0/1"
    r = cli.grade(IF_TASK, ["int g0/2", "ip add 192.168.10.1 255.255.255.0", "no shut", "desc LAN-USERS"])
    assert not r["correct"] and r["typed"][1]["note"].startswith("typed under interface gigabitethernet0/2")
    # a global command typed in a sub-mode is fine: IOS leaves the sub-mode for it
    item = {"prompt": "R1(config)#", "steps": [["interface g0/0"], ["ip address 10.0.0.1 255.255.255.252"], ["ip route 0.0.0.0 0.0.0.0 10.0.0.2"]]}
    assert grade(["int g0/0", "ip add 10.0.0.1 255.255.255.252", "ip route 0.0.0.0 0.0.0.0 10.0.0.2"], item)[0]
    assert grade(["int g0/0", "ip add 10.0.0.1 255.255.255.252", "exit", "ip route 0.0.0.0 0.0.0.0 10.0.0.2"], item)[0]


RANGE_TASK = {"prompt": "SW1(config)#", "steps": [["interface range GigabitEthernet0/1 - 2", "interface range GigabitEthernet0/1, GigabitEthernet0/2"],
                                                ["channel-group 1 mode active"], ["description UPLINK"]], "any_order": [[1, 2]]}


def test_a_step_that_opens_a_sub_mode_may_list_alternative_forms():
    assert cli.problems(RANGE_TASK) == []
    assert grade(["int range g0/1 - 2", "channel-g 1 mo act", "desc UPLINK"], RANGE_TASK)[0]
    # the second form opens the same sub-mode, so the commands under it are right too
    assert grade(["int range g0/1, g0/2", "desc UPLINK", "channel-group 1 mode active"], RANGE_TASK)[0]
    assert grade(["interface range gi0/1 , gi0/2", "channel-group 1 mode active", "description UPLINK"], RANGE_TASK)[0]
    # another range is none of the forms, and what follows it is under the wrong opening command
    ok, why, status = grade(["int range g0/1 - 3", "channel-group 1 mode active", "desc UPLINK"], RANGE_TASK)
    assert not ok and why == ["missing", "mode", "mode"] and status == ["extra", "mode", "mode"]
    # exit still leaves the sub-mode, whichever form opened it
    ok, why, _ = grade(["int range g0/1, g0/2", "exit", "channel-group 1 mode active", "desc UPLINK"], RANGE_TASK)
    assert not ok and why == ["", "mode", "mode"]
    r = cli.grade(RANGE_TASK, ["int range g0/1 - 3", "channel-group 1 mode active", "desc UPLINK"])
    assert r["typed"][1]["note"] == ("typed under interface range gigabitethernet0/1-3: it belongs under "
                                     "interface range gigabitethernet0/1-2")


def test_the_forms_of_a_step_must_open_the_same_mode():
    item = {"prompt": "R1(config)#", "steps": [["interface GigabitEthernet0/0", "interface GigabitEthernet0/0.10"], ["description WAN"]]}
    assert any("different modes" in e for e in cli.problems(item))
    # forms of a step that stays in its mode are unaffected
    assert cli.problems({**IF_TASK, "any_order": [], "steps": IF_TASK["steps"][:2] + [["ip address 192.168.10.1 255.255.255.0",
                                                                                         "ip address 192.168.10.1 255.255.255.0 secondary"]]}) == []


def test_each_line_comes_back_with_its_prompt_and_what_it_was():
    r = cli.grade(IF_TASK, ["int g0/1", "no shut", "foo", "desc LAN-USERS", "ip add 192.168.10.1 255.255.255.0"])
    assert [(t["prompt"], t["line"], t["status"]) for t in r["typed"]] == [
        ("R1(config)#", "int g0/1", "ok"), ("R1(config-if)#", "no shut", "ok"), ("R1(config-if)#", "foo", "extra"),
        ("R1(config-if)#", "desc LAN-USERS", "ok"), ("R1(config-if)#", "ip add 192.168.10.1 255.255.255.0", "ok")]
    assert r["typed"][2]["note"] == "not part of this task" and r["steps"][0]["expected"] == "interface GigabitEthernet0/1"


def test_linux_keeps_case_and_windows_does_not():
    lin = {"shell": "linux", "prompt": "admin@web01:~$", "steps": [["ls -R /etc"], ["ping -c 4 10.0.0.1"]]}
    assert cli.grade(lin, ["ls -R  /etc", "ping -c 4 10.0.0.1"])["correct"]
    assert not cli.grade(lin, ["ls -r /etc", "ping -c 4 10.0.0.1"])["correct"]           # -r is not -R
    assert cli.grade(lin, ["pwd", "ls -R /etc", "# check the gateway", "ping -c 4 10.0.0.1", "clear"])["correct"]
    assert not cli.grade(lin, ["ping -c 4 10.0.0.1", "ls -R /etc"])["correct"]           # no any_order: in order
    win = {"shell": "windows", "prompt": "C:\\>", "steps": [["ipconfig /all"], ["ipconfig /flushdns"]], "any_order": [[0, 1]]}
    assert cli.grade(win, ["IPCONFIG /FlushDNS", "cls", "ipconfig /ALL"])["correct"]
    assert not cli.grade(win, ["ipconfig /all", "ipconfig /renew", "ipconfig /flushdns"])["correct"]


def test_the_validator_finds_a_command_the_table_does_not_know():
    assert cli.problems(IF_TASK) == []
    bad = {**IF_TASK, "steps": [["interface g0/1"], ["ip adress 10.0.0.1 255.0.0.0"]], "any_order": []}
    assert "not a command the IOS table knows in interface configuration mode" in cli.problems(bad)[0]
    assert "not an IOS prompt" in cli.problems({**IF_TASK, "prompt": "Router$"})[0]
    moving = {**IF_TASK, "any_order": [[0, 1]]}
    assert "cannot change places" in cli.problems(moving)[0]
    dup = {**IF_TASK, "steps": [["interface g0/1", "int gi0/1"]], "any_order": []}
    assert "read as the same command" in cli.problems(dup)[0]


def test_every_cli_item_that_ships_is_right_with_any_of_its_forms():
    items = [it for it in packs.item_index().values() if it["type"] == "cli"]
    assert len(items) >= 4 and {it.get("shell", "ios") for it in items} >= {"ios", "linux", "windows"}
    for it in items:
        assert not cli.problems(it), it["id"]
        forms = cli.step_forms(it)
        key = [f[0] for f in forms]
        assert cli.grade(it, key)["correct"], it["id"]
        for n, step in enumerate(forms):
            for f in step[1:]:
                assert cli.grade(it, key[:n] + [f] + key[n + 1:])["correct"], (it["id"], f)
        assert not cli.grade(it, key[:-1])["correct"], it["id"]          # the last step left out
        assert engine.check(it, "cli", key)["correct"]
