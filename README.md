# DS-2026-27-Cloud-File-Service

## Structure

```
client/   cli_fich.py, notif_cli.py, szasar.py
server/   serv_fich.py, szasar.py
```

`szasar.py` (protocol definitions) exists in both folders so each side can run on its own.
If you change the protocol, update both copies.

The server uses the fixed port **50100**.

## Usage

Example:

```
./notif_cli.py <directory> [<username> [<password>]] | ./cli_fich.py [<server> [<port>]]
```

**PC 1 (Server):**
1. Open a terminal.
2. Get the IP address (`ifconfig`).
3. Go to the server folder: `cd server`
4. Run `python3 serv_fich.py`

Uploaded files are stored in `server/files/`.

**PC 2 (Client):**
1. Open a terminal and go to the client folder: `cd client`
2. Run `python3 notif_cli.py cloud sar sar | python3 cli_fich.py <IP-address-of-server>`

Every change in the `client/cloud/` folder is sent to the server.
