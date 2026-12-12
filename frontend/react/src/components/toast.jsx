/* Short notices in the corner of the screen. toast() can be called from anywhere. */

import { useEffect, useState } from "react";

let listener = null;
let nextId = 0;

export function toast(message) {
  listener?.({ id: ++nextId, message });
}

export function Toasts() {
  const [items, setItems] = useState([]);
  useEffect(() => {
    listener = (item) => {
      setItems((list) => [...list, item]);
      setTimeout(() => setItems((list) => list.filter((i) => i.id !== item.id)), 5000);
    };
    return () => { listener = null; };
  }, []);
  return (
    <div className="toasts" role="status" aria-live="polite">
      {items.map((item) => <div className="toast" key={item.id}>{item.message}</div>)}
    </div>
  );
}
