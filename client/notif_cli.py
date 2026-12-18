#!/usr/bin/env python3

import ctypes, ctypes.util, hashlib, os, struct, sys

# Menu options from cli_fich.py 
UPLOAD, DELETE, MKDIR, RMDIR, RENAME, EXIT = 3, 4, 5, 6, 7, 8

# inotify constants
IN_CLOSE_WRITE = 0x00000008	# file opened for writing and closed
IN_MOVED_FROM  = 0x00000040	# file renamed/moved: old name
IN_MOVED_TO    = 0x00000080	# file renamed/moved: new name
IN_CREATE      = 0x00000100	# directory created
IN_DELETE      = 0x00000200	# directory deleted
IN_DELETE_SELF = 0x00000400	# the watched directory itself was deleted
IN_MOVE_SELF   = 0x00000800	# the watched directory itself was moved
IN_Q_OVERFLOW  = 0x00004000	# event queue overflowed
IN_IGNORED     = 0x00008000	# the watch was removed
IN_ONLYDIR     = 0x01000000	# only watch if it is a directory
IN_ISDIR       = 0x40000000	# the event refers to a subdirectory


WATCH_MASK = ( IN_CLOSE_WRITE | IN_CREATE | IN_MOVED_TO | IN_MOVED_FROM | IN_DELETE |
               IN_DELETE_SELF | IN_MOVE_SELF | IN_ONLYDIR )

EVENT = struct.Struct( "iIII" )	


def log( text ):
	print( "[notif] " + text, file = sys.stderr, flush = True )

def send( *lines ):
	try:
		sys.stdout.write( "".join( line + "\n" for line in lines ) )
		sys.stdout.flush()
	except BrokenPipeError:		
		os.dup2( os.open( os.devnull, os.O_WRONLY ), sys.stdout.fileno() )
		sys.exit( 1 )

def validname( name ):
	return name.isascii() and not any( c in name for c in "?\r\n" )

def init_watch( directory ):
	libc = ctypes.CDLL( ctypes.util.find_library( "c" ) or "libc.so.6", use_errno = True )
	libc.inotify_add_watch.argtypes = ( ctypes.c_int, ctypes.c_char_p, ctypes.c_uint32 )
	fd = libc.inotify_init()
	if fd < 0:
		raise OSError( ctypes.get_errno(), "inotify_init" )
	if libc.inotify_add_watch( fd, os.fsencode( directory ), WATCH_MASK ) < 0:
		err = ctypes.get_errno()
		raise OSError( err, os.strerror( err ), directory )
	return fd

def events( fd ):
	"""Event generator (mask, name). One read might bring several events."""
	while True:
		data = os.read( fd, 1 << 16 )
		pos = 0
		while pos < len( data ):
			wd, mask, cookie, length = EVENT.unpack_from( data, pos )
			pos += EVENT.size
			name = data[pos:pos + length].rstrip( b"\0" )
			pos += length
			yield mask, os.fsdecode( name )


if __name__ == "__main__":
	if not 2 <= len( sys.argv ) <= 4:
		print( "Usage: {} <directory> [<username> [<password>]]".format( sys.argv[0] ), file = sys.stderr )
		exit( 2 )

	directory = os.path.abspath( sys.argv[1] )
	user = sys.argv[2] if len( sys.argv ) > 2 else "sar"
	password = sys.argv[3] if len( sys.argv ) > 3 else user	

	try:
		fd = init_watch( directory )
	except OSError as e:
		print( "Cannot watch {}: {}".format( directory, e.strerror ), file = sys.stderr )
		exit( 1 )

	log( "Watching {}".format( directory ) )
	send( user, password )

	moved_from = None		# old name of a renamed file, waiting for its new name
	sent = {}				# file name -> hash of the content last uploaded
	try:
		for mask, name in events( fd ):
			if mask & IN_Q_OVERFLOW:
				log( "Warning: events have been lost, the remote copy might not be up to date." )
				continue
			if mask & ( IN_DELETE_SELF | IN_MOVE_SELF | IN_IGNORED ):
				log( "The watched directory no longer exists." )
				break
			if not validname( name ):
				log( "Ignored {!r}: name not supported by the protocol.".format( name ) )
				continue

			path = os.path.join( directory, name )
			if mask & IN_MOVED_FROM and not mask & IN_ISDIR:
				moved_from = name			# wait for the new name
				continue
			if mask & IN_MOVED_TO and moved_from:
				log( "Rename {} -> {}".format( moved_from, name ) )
				send( str( RENAME ), os.path.join( directory, moved_from ), path )
				sent[name] = sent.pop( moved_from, None )
				moved_from = None
				continue
			if mask & IN_ISDIR:		
				if mask & ( IN_CREATE | IN_MOVED_TO ):
					log( "Create directory " + name )
					send( str( MKDIR ), path )
				elif mask & ( IN_DELETE | IN_MOVED_FROM ):
					log( "Remove directory " + name )
					send( str( RMDIR ), path )
			elif mask & ( IN_CLOSE_WRITE | IN_MOVED_TO ):
				try:
					with open( path, "rb" ) as f:
						digest = hashlib.sha256( f.read() ).hexdigest()
				except OSError:		# file already gone again
					continue
				if sent.get( name ) == digest:
					log( "Unchanged " + name + ", not uploaded" )
					continue
				sent[name] = digest
				log( "Upload " + name )
				send( str( UPLOAD ), path )
			elif mask & ( IN_DELETE | IN_MOVED_FROM ):
				sent.pop( name, None )
				log( "Delete " + name )
				send( str( DELETE ), path )
	except KeyboardInterrupt:
		pass

	send( str( EXIT ) )
