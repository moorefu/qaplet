// SPDX-License-Identifier: MIT
using System;
using System.Runtime.InteropServices;

// Read and set the explicit shortcut AppUserModelID in this local sample only.
// Browser windows are always read-only; Windows may derive an implicit ID.
public static class QapletShortcut {
    [StructLayout(LayoutKind.Sequential)]
    struct Key { public Guid format; public uint id; }
    [StructLayout(LayoutKind.Explicit,Size=24)]
    struct Variant {
        [FieldOffset(0)] public ushort type;
        [FieldOffset(8)] public IntPtr ptr;
    }
    [ComImport, Guid("886d8eeb-8cf2-4446-8d02-cdba1dbdcf99"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface PropertyStore {
        void GetCount(out uint count);
        void GetAt(uint index, out Key key);
        void GetValue(ref Key key, out Variant value);
        void SetValue(ref Key key, ref Variant value);
        void Commit();
    }
    [DllImport("shell32.dll",CharSet=CharSet.Unicode,ExactSpelling=true)]
    static extern int SHGetPropertyStoreFromParsingName(string path, IntPtr context, uint flags, ref Guid iid, out PropertyStore store);
    [DllImport("shell32.dll")]
    static extern int SHGetPropertyStoreForWindow(IntPtr handle, ref Guid iid, out PropertyStore store);
    [DllImport("ole32.dll")]
    static extern int PropVariantClear(ref Variant value);
    static Key ID = new Key {format=new Guid("9f4c2855-9f79-4b39-a8d0-e1d42de1d5f3"), id=5};
    static Guid iid = typeof(PropertyStore).GUID;

    static string ReadID(PropertyStore store) {
        try {
            Variant v; store.GetValue(ref ID, out v);
            try {
                if(v.type==0) return null;
                if(v.type!=31) throw new InvalidOperationException("Unexpected AppID type");
                return Marshal.PtrToStringUni(v.ptr);
            } finally {PropVariantClear(ref v);}
        } finally {Marshal.ReleaseComObject(store);}
    }
    public static string WindowID(IntPtr handle) {
        PropertyStore store;
        Marshal.ThrowExceptionForHR(SHGetPropertyStoreForWindow(handle,ref iid,out store));
        return ReadID(store);
    }
    public static string Initialize(string file,string application) {
        if ((application!="Orbit" && application!="Tide") || !file.EndsWith(".lnk"))
            throw new ArgumentException("Expected sample shortcut");
        PropertyStore store;
        Marshal.ThrowExceptionForHR(SHGetPropertyStoreFromParsingName(file,IntPtr.Zero,2,ref iid,out store));
        try {
            Variant v = new Variant{type=31,ptr=Marshal.StringToCoTaskMemUni("org.qaplet.sample."+application)};
            try {store.SetValue(ref ID, ref v); store.Commit();}
            finally {Marshal.FreeCoTaskMem(v.ptr);}
        } finally {Marshal.ReleaseComObject(store);}
        Marshal.ThrowExceptionForHR(SHGetPropertyStoreFromParsingName(file,IntPtr.Zero,0,ref iid,out store));
        return ReadID(store);
    }
}
