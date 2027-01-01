/** One A4 page. Plain black on white, so any printer does it well. */
export default function Poster({ salon, code, address }: { salon: { name: string; address: string; city: string }; code: string; address: string }) {
  return (
    <div className="flex h-full flex-col items-center justify-between bg-white px-[20mm] py-[22mm] text-center text-black">
      <div>
        <p className="text-[13pt] uppercase tracking-[0.2em]">Book online</p>
        <p className="mt-[6mm] break-words font-serif text-[40pt] font-semibold leading-[1.1]">{salon.name}</p>
      </div>
      <div>
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img src={code} alt="" className="mx-auto h-[105mm] w-[105mm]" />
        <p className="mt-[6mm] text-[20pt] font-semibold">Scan with your phone&rsquo;s camera</p>
        <p className="mt-[2mm] text-[14pt]">Choose a service and a time. Pay at the salon.</p>
      </div>
      <div className="text-[12pt]">
        <p className="break-all">{address.replace(/^https?:\/\//, "")}</p>
        <p className="mt-[2mm]">{salon.address}, {salon.city}</p>
      </div>
    </div>
  );
}
