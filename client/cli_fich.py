#!/usr/bin/env python3

import socket, sys, os
import szasar

SERVER = 'localhost'
PORT = 50100
ER_MSG = (
	"Correct.",
	"Unknown or unexpected command.",
	"Unknown user.",
	"Incorrect password or passphrase.",
	"Error creating file list.",
	"File does not exist.",
	"Error downloading file.",
	"An anonymous user does not have permission for this operation.",
	"File is too large.",
	"Error preparing file for upload.",
	"Error uploading file.",
	"Error deleting file.",
	"Error creating directory.",
	"Error removing directory.",
	"Error renaming file." )

MKDIR_CMD, RMDIR_CMD = "MKDI", "RMDI"

# Automatic mode: if standard input is not a terminal 
# the client does not show the menu
# or prompts and just executes the commands it reads.
AUTO = not sys.stdin.isatty()

def ask( prompt ):
	"""Reads a line from standard input, without the newline."""
	if not AUTO:
		return input( prompt )
	line = sys.stdin.readline()
	if not line:
		raise EOFError( "end of standard input" )
	return line.rstrip( "\r\n" )

class Menu:
	List, Download, Upload, Delete, MkDir, RmDir, Rename, Exit = range( 1, 9 )
	Options = ( "File list", "Download file", "Upload file", "Delete file",
	            "Create directory", "Remove directory", "Rename file", "Exit" )

	def menu():
		if not AUTO:
			print( "+{}+".format( '-' * 30 ) )
			for i,option in enumerate( Menu.Options, 1 ):
				print( "| {}.- {:<25}|".format( i, option ) )
			print( "+{}+".format( '-' * 30 ) )

		while True:
			try:
				selected = int( ask( "Select an option: " ) )
			except EOFError:		# input closed: exit gracefully
				return Menu.Exit
			except ValueError:
				print( "Invalid option." )
				continue
			if 0 < selected <= len( Menu.Options ):
				return selected
			else:
				print( "Invalid option." )

def iserror( message ):
	if( message.startswith( "ER" ) ):
		code = int( message[2:] )
		print( ER_MSG[code] )
		return True
	else:
		return False

def int2bytes( n ):
	if n < 1 << 10:
		return str(n) + " B  "
	elif n < 1 << 20:
		return str(round( n / (1 << 10) ) ) + " KiB"
	elif n < 1 << 30:
		return str(round( n / (1 << 20) ) ) + " MiB"
	else:
		return str(round( n / (1 << 30) ) ) + " GiB"

def validname( filename ):
	"""The protocol only supports ASCII names and uses '?' as a field separator."""
	return filename != "" and filename.isascii() and '?' not in filename



if __name__ == "__main__":
	if len( sys.argv ) > 3:
		print( "Usage: {} [<server> [<port>]]".format( sys.argv[0] ) )
		exit( 2 )

	if len( sys.argv ) >= 2:
		SERVER = sys.argv[1]
	if len( sys.argv ) == 3:
		PORT = int( sys.argv[2])

	s = socket.socket( socket.AF_INET, socket.SOCK_STREAM )
	s.connect( (SERVER, PORT) )

	try:
		while True:
			user = ask( "Enter username: " )
			message = "{}{}\r\n".format( szasar.Command.User, user )
			s.sendall( message.encode( "ascii" ) )
			message = szasar.recvline( s ).decode( "ascii" )
			if iserror( message ):
				if AUTO:		
					sys.exit( 1 )
				continue

			password = ask( "Enter password: " )
			message = "{}{}\r\n".format( szasar.Command.Password, password )
			s.sendall( message.encode( "ascii" ) )
			message = szasar.recvline( s ).decode( "ascii" )
			if not iserror( message ):
				break
			if AUTO:
				sys.exit( 1 )

		print( "Session started." )

		while True:
			option = Menu.menu()

			if option == Menu.List:
				message = "{}\r\n".format( szasar.Command.List )
				s.sendall( message.encode( "ascii" ) )
				message = szasar.recvline( s ).decode( "ascii" )
				if iserror( message ):
					continue
				filecount = 0
				print( "List of available files" )
				print( "-------------------------------" )
				while True:
					line = szasar.recvline( s ).decode("ascii")
					if line:
						filecount += 1
						fileinfo = line.split( '?' )
						print( "{:<20} {:>8}".format( fileinfo[0], int2bytes( int(fileinfo[1]) ) ) )
					else:
						break
				print( "-------------------------------" )
				if filecount == 0:
					print( "No files available." )
				else:
					plural = "s" if filecount > 1 else ""
					print( "{0} available file{1}.".format( filecount, plural ) )

			elif option == Menu.Download:
				filename = ask( "Indicate the file you want to download: " )
				message = "{}{}\r\n".format( szasar.Command.Download, filename )
				s.sendall( message.encode( "ascii" ) )
				message = szasar.recvline( s ).decode ("ascii" )
				if iserror( message ):
					continue
				filesize = int( message[2:] )
				message = "{}\r\n".format( szasar.Command.Download2 )
				s.sendall( message.encode( "ascii" ) )
				message = szasar.recvline( s ).decode( "ascii" )
				if iserror( message ):
					continue
				filedata = szasar.recvall( s, filesize )
				try:
					with open( filename, "wb" ) as f:
						f.write( filedata )
				except:
					print( "Could not save the file to disk." )
				else:
					print( "File {} has been downloaded successfully.".format( filename ) )

			elif option == Menu.Upload:
				# Receives local path but only
				# the filename is sent to the server.
				path = ask( "Indicate the file you want to upload: " )
				filename = os.path.basename( path )
				if not validname( filename ):
					print( "Invalid file name: {!r}.".format( filename ) )
					continue
				try:
					with open( path, "rb" ) as f:
						filedata = f.read()
				except OSError:
					print( "Could not access file {}.".format( path ) )
					continue
				filesize = len( filedata )	# read size, not stat size: file might have changed

				if AUTO:
					print( "Uploading {}...".format( filename ) )
				message = "{}{}?{}\r\n".format( szasar.Command.Upload, filename, filesize )
				s.sendall( message.encode( "ascii" ) )
				message = szasar.recvline( s ).decode( "ascii" )
				if iserror( message ):
					continue

				message = "{}\r\n".format( szasar.Command.Upload2 )
				s.sendall( message.encode( "ascii" ) )
				s.sendall( filedata )
				message = szasar.recvline( s ).decode( "ascii" )
				if not iserror( message ):
					print( "File {} has been sent successfully.".format( filename ) )

			elif option == Menu.Delete:
				path = ask( "Indicate the file you want to delete: " )
				filename = os.path.basename( path )
				if not validname( filename ):
					print( "Invalid file name: {!r}.".format( filename ) )
					continue
				if AUTO:
					print( "Deleting {}...".format( filename ) )
				message = "{}{}\r\n".format( szasar.Command.Delete, filename )
				s.sendall( message.encode( "ascii" ) )
				message = szasar.recvline( s ).decode( "ascii" )
				if not iserror( message ):
					print( "File {} has been deleted successfully.".format( filename ) )

			elif option == Menu.MkDir:
				path = ask( "Indicate the directory you want to create: " )
				dirname = os.path.basename( path.rstrip( "/" ) )
				if not validname( dirname ):
					print( "Invalid directory name: {!r}.".format( dirname ) )
					continue
				if AUTO:
					print( "Creating directory {}...".format( dirname ) )
				message = "{}{}\r\n".format( MKDIR_CMD, dirname )
				s.sendall( message.encode( "ascii" ) )
				message = szasar.recvline( s ).decode( "ascii" )
				if not iserror( message ):
					print( "Directory {} has been created successfully.".format( dirname ) )

			elif option == Menu.RmDir:
				path = ask( "Indicate the directory you want to remove: " )
				dirname = os.path.basename( path.rstrip( "/" ) )
				if not validname( dirname ):
					print( "Invalid directory name: {!r}.".format( dirname ) )
					continue
				if AUTO:
					print( "Removing directory {}...".format( dirname ) )
				message = "{}{}\r\n".format( RMDIR_CMD, dirname )
				s.sendall( message.encode( "ascii" ) )
				message = szasar.recvline( s ).decode( "ascii" )
				if not iserror( message ):
					print( "Directory {} has been removed successfully.".format( dirname ) )

			elif option == Menu.Rename:
				old = os.path.basename( ask( "File to rename: " ) )
				new = os.path.basename( ask( "New name: " ) )
				message = "{}{}?{}\r\n".format( szasar.Command.Rename, old, new )
				s.sendall( message.encode( "ascii" ) )
				if not iserror( szasar.recvline( s ).decode( "ascii" ) ):
					print( "File renamed." )

			elif option == Menu.Exit:
				message = "{}\r\n".format( szasar.Command.Exit )
				s.sendall( message.encode( "ascii" ) )
				message = szasar.recvline( s ).decode( "ascii" )
				break
	except EOFError as e:
		print( "Session ended: {}.".format( e or "end of input" ) )
	except KeyboardInterrupt:
		print()
	finally:
		s.close()
