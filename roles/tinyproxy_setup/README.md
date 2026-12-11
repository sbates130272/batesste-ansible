# tinyproxy_setup

Install and configure [tinyproxy](https://tinyproxy.github.io/), a
lightweight forward HTTP/HTTPS proxy, on Ubuntu.

Used on the homelan to give nodes without direct access a route to the
Claude API through a host that has one: the proxy host runs this role
and the clients point at it with `dotfiles_proxy_url`.

## Role Variables

| Variable | Default | Description |
| --- | --- | --- |
| `tinyproxy_setup_port` | `8888` | Port the proxy listens on |
| `tinyproxy_setup_listen` | `0.0.0.0` | Address the proxy binds to |
| `tinyproxy_setup_allow` | `[127.0.0.1, "::1"]` | Clients allowed to use the proxy (addresses or CIDR subnets) |
| `tinyproxy_setup_bind` | `""` | Source address for outbound connections; `0.0.0.0` forces IPv4 on hosts with a non-routable IPv6 address |
| `tinyproxy_setup_timeout` | `600` | Idle connection timeout in seconds |
| `tinyproxy_setup_max_clients` | `100` | Maximum simultaneous clients |
| `tinyproxy_setup_log_level` | `Info` | tinyproxy `LogLevel` |

The default access list is loopback only. Add the LAN subnet to serve
other hosts; anything not listed is refused.

## Opt-in

The setup recipes only apply this role to hosts that set
`tinyproxy_setup_enabled: true`.

## Example Playbook

```yaml
- hosts: proxy_host
  roles:
    - role: sbates130272.batesste.tinyproxy_setup
      vars:
        tinyproxy_setup_allow:
          - 127.0.0.1
          - "::1"
          - 10.0.0.0/24
```

On WSL2 the Windows firewall must also allow inbound connections to the
proxy port for other hosts to reach it.
