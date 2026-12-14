//go:build js && wasm

package main

import (
	"encoding/json"
	"syscall/js"
)

// Browser edition runs in a disposable Web Worker, without network storage.
func init() {
	for w := 0; w < 5; w++ {
		db = append(db, world(w))
	}
	js.Global().Set("promQuery", js.FuncOf(func(_ js.Value, args []js.Value) any {
		data, _ := json.Marshal(run(args[0].String()))
		return string(data)
	}))
	js.Global().Call("postMessage", "ready")
	select {}
}
