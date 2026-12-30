import CoreBluetooth
import CryptoKit
import Foundation

// Keep input images and the local progress log next to the app bundle.
let base = Bundle.main.bundleURL.deletingLastPathComponent()
let epoch = ProcessInfo.processInfo.systemUptime
var history = ""
func log(_ text: String) {
  let entry = String(format: "%.2f ", ProcessInfo.processInfo.systemUptime - epoch) + text
  print(entry)
  history += entry + "\n"
  try? history.write(
    to: base.appendingPathComponent("transfer.log"), atomically: true, encoding: .utf8)
}
func word(_ n: Int, _ count: Int = 4) -> Data {
  Data((0..<count).map { UInt8(truncatingIfNeeded: n >> ($0 * 8)) })
}
func digest(_ d: Data) -> String {
  SHA256.hash(data: d).map { String(format: "%02x", $0) }.joined()
}
struct Payload {
  let bytes: Data
  let name: String
  let size: Int
  init(_ suffix: String, _ n: Int, _ expected: String, _ sentHash: String) throws {
    name = "R370XXU0ATI1" + suffix + ".img"
    var d = try Data(contentsOf: base.appendingPathComponent(name))
    guard d.count == n, digest(d) == expected else {
      throw NSError(domain: "image integrity", code: 1)
    }
    size = n
    d.append(d.reduce(0, ^))
    guard digest(d) == sentHash else { throw NSError(domain: "wire integrity", code: 2) }
    bytes = d
  }
  func next(_ i: Int) -> Int { min(4880, bytes.count - i) }
}
func load() throws -> [Payload] {
  return try [
    Payload(
      "_rsrc", 20_889_821, "cd757df8b1146c882b2e7f0d2dba010b8b54393cfd6c337107c48084b542069b",
      "e93dfbbe81261a112969d48a66478a15df1e3e1aa6ed2be4d0bf82a9fa07edf8"),
    Payload(
      "", 1_654_848, "f08924b9d0b83ff7e4e7625f6da51f4bb539dc3a1fe53b64c756cc6df7253418",
      "d7b08fc44fcecc284d89e627b6b171122e334999de850757439f4faaa34076a3"),
  ]
}
let ids = [
  "size": "8BE5EA27-BF5B-47B2-A0A9-D3E2EC9E49E3",
  "mem": "8082CAA8-41A6-4021-91C6-56F9B954CC34",
  "gpio": "724249F0-5EC3-4B5F-8804-42345AF08651",
  "len": "9D84B9A3-000C-49D8-9183-855B673FDA31",
  "data": "457871E8-D516-4CA1-9116-57D0B17B9CB2",
  "status": "5F78DF94-798C-46F5-990A-B3EB6A065C88",
  "cap": "42C3DFDD-77BE-4D9C-8454-8F875267FB3B",
  "version": "64B4E8B5-0DE5-401B-A21D-ACC8DB3B913A",
  "model": "2A24", "fw": "2A26",
]
func selftest(_ images: [Payload]) {
  precondition(
    word(0x1300_0000) == Data([0, 0, 0, 19]) && word(0x0506_0300) == Data([0, 3, 6, 5]))
  precondition(word(4880, 2) == Data([16, 19]))
  for img in images {
    var i = 0
    var blocks = 0
    var pkts = 0
    var result = Data()
    while i < img.bytes.count {
      let stop = i + img.next(i)
      while i < stop {
        let end = min(i + 244, stop)
        result.append(img.bytes.subdata(in: i..<end))
        i = end
        pkts += 1
      }
      blocks += 1
    }
    precondition(result == img.bytes && result.reduce(0, ^) == 0)
    log("offline OK \(img.name) blocks \(blocks) packets \(pkts) wire bytes \(result.count)")
  }
}
final class Uploader: NSObject, CBCentralManagerDelegate, CBPeripheralDelegate {
  let imgs: [Payload]
  let send: Bool
  var c: CBCentralManager!
  var p: CBPeripheral!
  var chars = [String: CBCharacteristic]()
  var services = 0
  var reads = ["model", "fw", "cap", "version", "status"]
  var phase = "scan"
  var watchdog: DispatchWorkItem?
  var end = false
  var file = 0, offset = 0, limit = 0, acked = 0
  var pending: String?
  var gotReady = false
  var didFinish = false
  var lastLog = Date.distantPast
  var count = 0
  init(_ data: [Payload], _ live: Bool) {
    imgs = data
    send = live
    super.init()
  }
  func start() {
    log("start \(Date()) live=\(send)")
    c = CBCentralManager(delegate: self, queue: nil)
    arm(155)
  }
  func arm(_ secs: Double = 45) {
    watchdog?.cancel()
    let w = DispatchWorkItem { [weak self] in self?.stop("timeout") }
    watchdog = w
    DispatchQueue.main.asyncAfter(deadline: .now() + secs, execute: w)
  }
  func stop(_ why: String) {
    if end { return }
    end = true
    watchdog?.cancel()
    log("stop \(why) phase=\(phase) file=\(file) ACK=\(acked) queued=\(offset)")
    c.stopScan()
    if let link = p { c.cancelPeripheralConnection(link) }
    DispatchQueue.main.asyncAfter(deadline: .now() + 1) {
      exit((self.didFinish || why == "link check passed") ? 0 : 1)
    }
  }
  func centralManagerDidUpdateState(_ central: CBCentralManager) {
    log("radio \(central.state.rawValue)")
    guard !end, central.state == .poweredOn, phase == "scan" else {
      stop("radio unavailable")
      return
    }
    central.scanForPeripherals(
      withServices: nil, options: [CBCentralManagerScanOptionAllowDuplicatesKey: true])
  }
  func centralManager(
    _ central: CBCentralManager, didDiscover dev: CBPeripheral, advertisementData a: [String: Any],
    rssi signal: NSNumber
  ) {
    guard phase == "scan", !end,
      (a[CBAdvertisementDataLocalNameKey] as? String ?? dev.name) == "Galaxy Fit (\(bandID))",
      (a[CBAdvertisementDataManufacturerDataKey] as? Data)?.starts(with: [0x75, 0]) == true,
      (a[CBAdvertisementDataIsConnectable] as? NSNumber)?.boolValue == true,
      (-75 ... -1).contains(signal.intValue)
    else { return }
    p = dev
    dev.delegate = self
    central.stopScan()
    phase = "connect"
    arm(25)
    log("RSSI \(signal)")
    central.connect(dev, options: nil)
  }
  func centralManager(_ central: CBCentralManager, didConnect dev: CBPeripheral) {
    guard !end else { return }
    phase = "discover"
    arm()
    dev.discoverServices([CBUUID(string: "FEF5"), CBUUID(string: "180A")])
  }
  func centralManager(
    _ central: CBCentralManager, didDisconnectPeripheral dev: CBPeripheral, error: Error?
  ) {
    log("disconnected")
    stop(didFinish ? "reboot requested, verify version" : "link closed")
  }
  func centralManager(
    _ central: CBCentralManager, didFailToConnect dev: CBPeripheral, error: Error?
  ) { stop("connection failed \(String(describing:error))") }
  func peripheral(_ dev: CBPeripheral, didDiscoverServices error: Error?) {
    guard !end, error == nil, let ss = dev.services else {
      stop("service error")
      return
    }
    let relevant = ss.filter { ["180A", "FEF5"].contains($0.uuid.uuidString) }
    guard relevant.count == 2 else {
      stop("services missing")
      return
    }
    services = 2
    for s in relevant { dev.discoverCharacteristics(nil, for: s) }
  }
  func peripheral(
    _ dev: CBPeripheral, didDiscoverCharacteristicsFor service: CBService, error: Error?
  ) {
    guard !end, error == nil else {
      stop("characteristic error")
      return
    }
    for ch in service.characteristics ?? [] {
      if let key = ids.first(where: { $0.value == ch.uuid.uuidString })?.key,
        (["model", "fw"].contains(key) ? "180A" : "FEF5") == service.uuid.uuidString
      {
        guard chars[key] == nil else {
          stop("ambiguous device")
          return
        }
        chars[key] = ch
      }
    }
    services -= 1
    if services == 0 {
      guard chars.count == ids.count,
        ["mem", "size", "len", "gpio"].allSatisfy({ chars[$0]!.properties.contains(.write) }),
        chars["data"]!.properties.contains(.writeWithoutResponse),
        chars["status"]!.properties.contains(.notify)
      else {
        stop("unsupported GATT")
        return
      }
      phase = "read"
      readNext()
    }
  }
  func readNext() {
    if let key = reads.first {
      p.readValue(for: chars[key]!)
      return
    }
    phase = "settle"
    DispatchQueue.main.asyncAfter(deadline: .now() + 3) {
      if self.end { return }
      self.phase = "confirm"
      self.p.readValue(for: self.chars["fw"]!)
    }
  }
  func peripheral(_ dev: CBPeripheral, didUpdateValueFor ch: CBCharacteristic, error: Error?) {
    if end { return }
    guard error == nil, let d = ch.value else {
      stop("read failed \(String(describing:error))")
      return
    }
    if phase == "read", let key = reads.first, chars[key] === ch {
      let expected: [String: Data] = [
        "model": Data("SM-R370".utf8), "fw": Data("R370XXU0ATD2".utf8), "version": Data([13]),
        "cap": word(244, 2), "status": Data([0]),
      ]
      log("check \(key) \(d.map{String(format:"%02x",$0)}.joined())")
      guard expected[key] == d else {
        stop("unexpected \(key)")
        return
      }
      reads.removeFirst()
      readNext()
      return
    }
    if phase == "confirm", ch === chars["fw"] {
      let mtu = p.maximumWriteValueLength(for: .withoutResponse)
      log("firmware \(String(decoding:d,as:UTF8.self)) maxPayload \(mtu)")
      guard d == Data("R370XXU0ATD2".utf8), mtu >= 244 else {
        stop("link or firmware mismatch")
        return
      }
      phase = "notify"
      p.setNotifyValue(true, for: chars["status"]!)
      return
    }
    guard ch === chars["status"], d.count == 1, let s = d.first else {
      stop("invalid status")
      return
    }
    handle(s)
  }
  func peripheral(
    _ dev: CBPeripheral, didUpdateNotificationStateFor ch: CBCharacteristic, error: Error?
  ) {
    guard !end, phase == "notify", error == nil, ch.isNotifying else {
      stop("notify error \(String(describing:error))")
      return
    }
    log("notification enabled")
    if send {
      begin()
    } else {
      phase = "test only"
      stop("link check passed")
    }
  }
  // Both passes declare the combined raw size. The XOR trailers count only on the wire.
  func begin() {
    guard !end, send, file < 2 else { return }
    offset = 0
    limit = 0
    acked = 0
    count = 0
    gotReady = false
    log("start \(imgs[file].name)")
    phase = "size"
    write("size", word(imgs[0].size + imgs[1].size))
  }
  func write(_ key: String, _ bytes: Data) {
    guard send, !end, pending == nil, p.state == .connected else {
      stop("control write invalid")
      return
    }
    pending = key
    arm()
    if key != "len" || offset == 0 {
      log("control \(phase) \(bytes.map{String(format:"%02x",$0)}.joined())")
    }
    p.writeValue(bytes, for: chars[key]!, type: .withResponse)
  }
  func peripheral(_ dev: CBPeripheral, didWriteValueFor ch: CBCharacteristic, error: Error?) {
    if end { return }
    guard let k = pending, chars[k] === ch, error == nil else {
      stop("write failed \(String(describing:error))")
      return
    }
    pending = nil
    switch phase {
    case "size":
      phase = "mem"
      write("mem", word(0x1300_0000))
    case "mem": if gotReady { gpio() }
    case "gpio": setLength()
    case "len": sendBlock()
    case "end": if gotReady { nextFile() }
    case "reboot":
      log("reboot acknowledged")
      arm(10)
    default: stop("unexpected response")
    }
  }
  func gpio() {
    phase = "gpio"
    write("gpio", word(0x0506_0300))
  }
  func setLength() {
    phase = "len"
    write("len", word(imgs[file].next(offset), 2))
  }
  func sendBlock() {
    phase = "stream"
    arm()
    limit = offset + imgs[file].next(offset)
    pump()
  }
  func pump() {
    guard !end, phase == "stream" else { return }
    while offset < limit && p.canSendWriteWithoutResponse {
      guard p.maximumWriteValueLength(for: .withoutResponse) >= 244, p.state == .connected else {
        stop("link changed")
        return
      }
      let j = min(offset + 244, limit)
      let bytes = imgs[file].bytes.subdata(in: offset..<j)
      offset = j
      if offset == limit { phase = "ack" }
      p.writeValue(bytes, for: chars["data"]!, type: .withoutResponse)
    }
  }
  func peripheralIsReady(toSendWriteWithoutResponse peripheral: CBPeripheral) { pump() }
  // A notification can race the response to a control write. Wait for both.
  func handle(_ status: UInt8) {
    if status != 2 || phase != "ack" { log("status \(status) phase \(phase)") }
    switch (phase, status) {
    case ("mem", 1), ("mem", 16):
      gotReady = true
      if pending == nil { gpio() }
    case ("ack", 2):
      acked = offset
      count += 1
      let remaining = imgs[file].bytes.count - offset
      if count == 1 || remaining == 0 || Date().timeIntervalSince(lastLog) > 10 {
        lastLog = Date()
        log("confirmed \(file) block \(count) bytes \(acked)/\(imgs[file].bytes.count)")
      }
      if remaining == 0 {
        gotReady = false
        phase = "end"
        write("mem", word(0xfe00_0000))
      } else if remaining < 4880 {
        setLength()
      } else {
        sendBlock()
      }
    case ("end", 2):
      gotReady = true
      if pending == nil { nextFile() }
    default: stop("unexpected SUOTA status \(status)")
    }
  }
  func nextFile() {
    log("image accepted \(imgs[file].name)")
    phase = "waiting"
    arm()
    DispatchQueue.main.asyncAfter(deadline: .now() + 3) {
      if self.end { return }
      if self.file == 0 {
        self.file = 1
        self.begin()
      } else {
        self.phase = "reboot"
        self.didFinish = true
        self.write("mem", word(0xfd00_0000))
      }
    }
  }
}
let images = try load()
selftest(images)

// No arguments runs only the offline packet test. Never compile a device ID into the app.
let args = Array(CommandLine.arguments.dropFirst())
if args.isEmpty { exit(0) }
let bandID = args.last ?? ""
guard args.count == 2, ["--check-link", "--apply-TI1"].contains(args[0]),
  bandID.count == 4, bandID.allSatisfy({ $0.isASCII && $0.isHexDigit && !$0.isLowercase })
else {
  log("Expected --check-link ABCD or --apply-TI1 ABCD with four uppercase hex digits")
  exit(2)
}
let app = Uploader(images, args[0] == "--apply-TI1")

let hold = ProcessInfo.processInfo.beginActivity(
  options: [.userInitiated, .idleSystemSleepDisabled], reason: "Galaxy Fit SM-R370")
app.start()
RunLoop.main.run()
