// Every DSH / packaging process is restricted to the two ephemeral lab sockets.
// Only the Python relay, and only under --live, may contact the official API.
'use strict'
const net = require('node:net')
const ports = new Set((process.env.SYNTHETIC_PORTS || '').split(',').map(Number))
const connect = net.Socket.prototype.connect
net.Socket.prototype.connect = function (...args) {
  let a = Array.isArray(args[0]) ? args[0] : args
  const options = typeof a[0] === 'object' ? a[0] : {port: a[0], host: a[1]}
  if (options.host !== '127.0.0.1' || !ports.has(Number(options.port))) {
    throw new Error('This synthetic profile can only use its loopback servers.')
  }
  return connect.apply(this, args)
}
