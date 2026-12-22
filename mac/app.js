// L Editor : fenêtre native (WKWebView) autour du serveur Python local.
// Compilé en application par build_app.sh (osacompile -l JavaScript -s).
ObjC.import("Cocoa");
ObjC.import("WebKit");

var PORT = 8765;
var win = null, web = null, delegate = null;

function resources() {
  return $.NSBundle.mainBundle.resourcePath.js;
}

function findPython() {
  var cands = ["/opt/anaconda3/bin/python3", "/opt/homebrew/bin/python3", "/usr/local/bin/python3",
    "/Library/Frameworks/Python.framework/Versions/Current/bin/python3"];
  var fm = $.NSFileManager.defaultManager;
  for (var i = 0; i < cands.length; i++) if (fm.isExecutableFileAtPath(cands[i])) return cands[i];
  return null;
}

function serverUp() {
  var d = $.NSData.dataWithContentsOfURL($.NSURL.URLWithString("http://127.0.0.1:" + PORT + "/api/ping"));
  return !d.isNil();
}

function fail(msg) {
  var a = $.NSAlert.alloc.init;
  a.messageText = "L Editor";
  a.informativeText = msg;
  a.runModal;
  $.NSApp.terminate(null);
}

function run() {
  var app = Application.currentApplication();
  app.includeStandardAdditions = true;
  if (!serverUp()) {
    var py = findPython();
    if (!py) return fail("Python 3 est introuvable sur ce Mac.");
    var pid = $.NSProcessInfo.processInfo.processIdentifier;
    var log = $.NSHomeDirectory().js + "/Library/Logs/PCMEditor.log";
    app.doShellScript("'" + py + "' '" + resources() + "/server.py' --no-browser --parent-pid " + pid +
      " >> '" + log + "' 2>&1 &");
    for (var i = 0; i < 100 && !serverUp(); i++) delay(0.1);
    if (!serverUp()) return fail("Le moteur de l'application n'a pas démarré.\nVoir ~/Library/Logs/PCMEditor.log");
  }

  try {
    ObjC.registerSubclass({
      name: "PCMWinDelegate", superclass: "NSObject", protocols: ["NSWindowDelegate"],
      methods: {
        "windowShouldClose:": { types: ["bool", ["id"]], implementation: function () {
          var d = $.NSData.dataWithContentsOfURL($.NSURL.URLWithString("http://127.0.0.1:" + PORT + "/api/pending"));
          if (d.isNil()) return true;
          var txt = $.NSString.alloc.initWithDataEncoding(d, $.NSUTF8StringEncoding).js;
          var n = JSON.parse(txt).pending;
          if (!n) return true;
          var a = $.NSAlert.alloc.init;
          a.messageText = n + " modification(s) non enregistrée(s)";
          a.informativeText = "Si vous fermez maintenant, elles seront perdues.";
          a.addButtonWithTitle("Annuler");
          a.addButtonWithTitle("Fermer sans enregistrer");
          return a.runModal == $.NSAlertSecondButtonReturn;
        } },
        "windowWillClose:": { types: ["void", ["id"]], implementation: function () { $.NSApp.terminate(null); } }
      }
    });
  } catch (e) {}

  var screen = $.NSScreen.mainScreen.visibleFrame;
  var w = Math.min(1500, screen.size.width - 60), h = Math.min(900, screen.size.height - 60);
  var rect = $.NSMakeRect(screen.origin.x + (screen.size.width - w) / 2, screen.origin.y + (screen.size.height - h) / 2, w, h);
  var style = $.NSWindowStyleMaskTitled | $.NSWindowStyleMaskClosable | $.NSWindowStyleMaskMiniaturizable | $.NSWindowStyleMaskResizable;
  win = $.NSWindow.alloc.initWithContentRectStyleMaskBackingDefer(rect, style, $.NSBackingStoreBuffered, false);
  win.title = "L Editor";
  win.minSize = $.NSMakeSize(900, 500);
  win.releasedWhenClosed = false;
  win.setFrameAutosaveName("PCMEditorMain");

  var conf = $.WKWebViewConfiguration.alloc.init;
  web = $.WKWebView.alloc.initWithFrameConfiguration(win.contentView.bounds, conf);
  web.autoresizingMask = $.NSViewWidthSizable | $.NSViewHeightSizable;
  win.contentView.addSubview(web);
  web.loadRequest($.NSURLRequest.requestWithURL($.NSURL.URLWithString("http://127.0.0.1:" + PORT + "/?app=1")));

  delegate = $.PCMWinDelegate.alloc.init;
  win.delegate = delegate;
  $.NSApp.setActivationPolicy($.NSApplicationActivationPolicyRegular);
  win.makeKeyAndOrderFront(null);
  $.NSApp.activateIgnoringOtherApps(true);
}

function reopen() {
  if (win) win.makeKeyAndOrderFront(null);
}

function quit() {
  return true;
}

