Example:
./notif_cli.py <directory> [<username> [<password>]] | ./cli_fich.py [<server> [<port>]]

We choose a fixed port 50100 for our case!



Usage:

PC 1 (Server):
1. Open Terminal 
2. Get IP Adress (ifconfig)
3. Open a Terminal in the Folder SAR_BDE
4. Type "python3 serv_fich.py"

PC 2 Client:
1. Open Terminal in the Folder SAR_BDE
2. Type "python3 notif_cli.py cloud sar sar | python3 cli_fich.py [IP-AdressServer]


