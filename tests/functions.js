'use strict';

const { v4: uuidv4 } = require('uuid');
const io = require('socket.io-client');

module.exports = {
  generateUserAndRoom: function(userContext, events, done) {
    const userId = uuidv4();
    const username = `user_${userId.substr(0, 8)}`;
    const roomId = uuidv4();
    const roomName = `room_${roomId.substr(0, 8)}`;

    userContext.vars.userId = userId;
    userContext.vars.username = username;
    userContext.vars.roomId = roomId;
    userContext.vars.roomName = roomName;
    return done();
  },


  setHeaders: function (context, events, done) {
    const sessionCookie = context.vars.session[0]
        .split(';')[0]  // Remove cookie attributes
        .split('=')[1]; // Get just the value after "session="
    
    console.log('  - Processed Cookie Header:', sessionCookie);

    context.config.socketio.extraHeaders = {
      'Cookie': `session=${sessionCookie}`
    };
    return done();
  },

  connectSocket: function(context, events, done) {
    console.log('🔹 Attempting Socket.IO connection with:');
    // console.log('  - Cookies:', context.vars.session);
    console.log('  - Room ID:', context.vars.roomId);

    

    const sessionCookie = context.vars.session[0]
        .split(';')[0]  // Remove cookie attributes
        .split('=')[1]; // Get just the value after "session="
    
    console.log('  - Processed Cookie Header:', sessionCookie);
    const socket = io("http://localhost:3000", {
      transports: ["websocket"],
      extraHeaders: {
        'Cookie': `session=${sessionCookie}`
      }
    });

    // context.config.socketio.extraHeaders = {
    //   'Cookie': `session=${sessionCookie}`
    // };

    context.vars.socket = socket;

    socket.on("connect", () => {
      console.log("✅ Socket connected");
      // Simple emit without waiting for acknowledgment
      // socket.emit("join", context.vars.roomId);

      const message = {
        text: `Lets start any ideas?`,
        room: context.vars.roomId,
        username: context.vars.username
      };
  
      for (let i = 0; i < 5; i++) {
        setTimeout(() => {
          socket.emit("message", message);
        }, i * 1000);
      }
      done();
    });

    socket.on("connect_error", (err) => {
      console.error("❌ Connection error:", err);
      context.vars.errorMessage = err.message;
      done(err);
    });

    socket.on("error", (err) => {
      console.error("❌ Socket error:", err);
      context.vars.errorMessage = err.message;
      done(err);
    });
  },

  emitMessage: function(context, events, done) {
    const socket = context.vars.socket;
    console.log("Emitting messagge");
    if (!socket || !socket.connected) {
      console.error("❌ Socket is not connected");
      done(new Error("Socket not connected"));
    }

    const message = {
      text: `Hello from ${context.vars.username} at ${new Date().toISOString()}`,
      room: context.vars.roomId,
      username: context.vars.username
    };

    socket.emit("message", message);
    console.log("🗨️  Emitted message:", message);
    done();
  },

  disconnectSocket: function(context, events, done) {
    const socket = context.vars.socket;
    if (socket && socket.connected) {
      socket.disconnect();
      console.log("🔌 Socket disconnected");
    }
    done();
  }
};