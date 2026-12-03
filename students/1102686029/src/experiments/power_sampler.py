"""Host-side Jetson Thor power sampler (no sudo): INA3221 VDD_GPU / VDD_CPU_SOC_MSS + INA238 VIN.
Writes CSV: epoch, gpu_mW, cpu_soc_mW, vin_mW.  Stop with SIGTERM.
    python3 power_sampler.py out.csv [period_s]"""
import glob, os, signal, sys, time
def find(name):
    for d in glob.glob("/sys/class/hwmon/hwmon*"):
        if open(os.path.join(d, "name")).read().strip() == name:
            return d
ina3221, ina238 = find("ina3221"), find("ina238")
lab = {open(f).read().strip(): f.split("in")[-1].split("_")[0] for f in glob.glob(ina3221 + "/in*_label")}
def rail(ch):
    return int(open(f"{ina3221}/in{ch}_input").read()) * int(open(f"{ina3221}/curr{ch}_input").read()) / 1000.0
period = float(sys.argv[2]) if len(sys.argv) > 2 else 0.02
run = [True]; signal.signal(signal.SIGTERM, lambda *a: run.__setitem__(0, False))
with open(sys.argv[1], "w") as f:
    f.write("epoch,gpu_mW,cpu_soc_mW,vin_mW\n")
    while run[0]:
        t = time.time()
        f.write(f"{t:.3f},{rail(lab['VDD_GPU']):.0f},{rail(lab['VDD_CPU_SOC_MSS']):.0f},{int(open(ina238 + '/power1_input').read()) / 1000:.0f}\n")
        time.sleep(max(0, period - (time.time() - t)))
