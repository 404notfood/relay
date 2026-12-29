<script lang="ts">
  // Stable highlights across renders.
  function ripples() {
    let seed = 42;
    const rand = () => (seed = (seed * 16807) % 2147483647) / 2147483647;
    return Array.from({ length: 390 }, (_, i) => {
      const t = rand(),
        glint = i < 155;
      return {
        x: glint ? 230 + (rand() - 0.5) * (45 + 220 * t) : rand() * 900 - 50,
        y: 541 + 245 * t * t,
        w: 3 + rand() * (glint ? 38 : 100),
        alpha: glint ? 0.82 - t * 0.64 : rand() * 0.32,
      };
    });
  }
  const waves = ripples();
</script>

<svg
  viewBox="0 0 800 1000"
  preserveAspectRatio="xMidYMid slice"
  aria-hidden="true"
  class="absolute inset-0 w-full h-full"
>
  <defs>
    <linearGradient id="sky" x2="0" y2="1">
      <stop stop-color="#4674ed" /><stop
        offset=".43"
        stop-color="#95c3ff"
      /><stop offset=".73" stop-color="#ffceae" /><stop
        offset="1"
        stop-color="#ff996f"
      />
    </linearGradient>
    <linearGradient id="sea" x2="0" y2="1">
      <stop stop-color="#829ffe" /><stop
        offset=".45"
        stop-color="#3159c5"
      /><stop offset="1" stop-color="#112861" />
    </linearGradient>
    <radialGradient id="glow">
      <stop stop-color="#fff5c3" /><stop
        offset="1"
        stop-color="#ffcb9c"
        stop-opacity="0"
      />
    </radialGradient>
    <linearGradient id="beam">
      <stop stop-color="white" stop-opacity="0" /><stop
        offset="1"
        stop-color="#fffad5"
        stop-opacity=".8"
      />
    </linearGradient>
    <filter id="grain">
      <feTurbulence baseFrequency=".64" numOctaves="3" stitchTiles="stitch" />
    </filter>
    <path
      id="bird"
      d="M0 0Q12 -2 19 6Q24 -7 42 -10Q27 -4 20 11Q12 2 0 0"
      fill="#192f70"
    />
    <path
      id="pine"
      d="M0 0l-7 32 4 -2 -10 26 6 -2 -11 26 15 -3 1 11h4l1 -11 15 3 -12 -27 7 3 -10 -27 5 4Z"
    />
  </defs>
  <path fill="url(#sky)" d="M0 0H800V560H0Z" />
  <circle cx="244" cy="447" r="290" fill="url(#glow)" />
  <circle cx="244" cy="447" r="68" fill="#fff9db" />
  <g fill="#fff4e8" opacity=".55">
    <path
      d="M0 282Q47 258 115 272Q154 274 184 289L330 302H0M800 169Q750 159 699 183L497 204H800M800 330L661 340H800M0 399L221 413H0M319 365L433 354L517 365Z"
    />
  </g>
  <use href="#bird" transform="translate(308 242) rotate(-8)" /><use
    href="#bird"
    transform="translate(251 266) scale(.66)"
  /><use href="#bird" transform="translate(355 281) scale(.52)" />
  <path
    fill="#a492c2"
    d="M0 416L85 455 138 461 181 488 245 494 332 521 390 514 485 482 572 477 800 370V561H0Z"
  />
  <path
    fill="#687dcc"
    d="M0 443L118 492 168 493 203 513 291 540H0M308 541L410 506 452 504 564 453 800 390V554Z"
  />
  <path fill="#385eb7" d="M0 483L62 497 99 522 168 537 0 562Z" />
  <path fill="url(#sea)" d="M0 540H800V1000H0Z" />
  {#each waves as w}<rect
      x={w.x}
      y={w.y}
      width={w.w}
      height="1.7"
      fill="#fff8d8"
      opacity={w.alpha}
    />{/each}
  <path fill="#253f88" d="M0 515L44 535 57 550 122 564H0Z" />
  <g transform="translate(164 612)">
    <path fill="#fff7da" d="M0 0H-26L0 -47ZM4 0V-38L17 0Z" /><path
      fill="#173476"
      d="M-31 4H23L14 10H-23Z"
    />
  </g>
  <g fill="#244693">
    {#each [665, 687, 706, 725, 748, 773, 795] as x, i}<use
        href="#pine"
        transform={'translate(' +
          x +
          ' ' +
          (457 - 15 * i - 22 * (i % 2)) +
          ') scale(' +
          (0.72 + i * 0.1) +
          ')'}
      />{/each}
  </g>
  <path fill="url(#beam)" d="M-20 119L563 312V329L-20 383Z" />
  <g transform="translate(560 320)">
    <path d="M-17 26L-34 195H34L17 26Z" fill="#fff3d4" />
    <path d="M0 26L-4 195H34L17 26Z" fill="#8ba1db" />
    <path fill="#ed6048" d="M-21 62H21L25 101H-25Z" />
    <path fill="#a63946" d="M0 62H21L25 101H-1Z" />
    <path
      fill="#192e64"
      d="M-29 17H29L19 30H-19ZM-18 17V-12H18V17ZM-24 -12L-3 -27V-34H3V-27L24 -12ZM-5 122H3V138H-5ZM-6 44H1V54H-6Z"
    />
    <path fill="#fff8ac" d="M-14 -8H13V10H-14Z" />
    <path
      fill="none"
      stroke="#1b336d"
      stroke-width="2"
      d="M-30 20V4H30V20M0 -32V-47M-7 -10V12M6 -10V12"
    />
    <path fill="#fff1d4" d="M31 159L57 135 83 159V198H31Z" /><path
      fill="#617bc5"
      d="M83 158H133V198H83Z"
    />
    <path fill="#b63639" d="M22 161L55 130H111L140 161H81L55 139 33 161Z" />
    <path
      fill="#192e64"
      d="M50 169H63V195H50ZM96 169H105V181H96ZM113 169H122V181H113Z"
    />
  </g>
  <path
    fill="#233e89"
    d="M800 414L702 488 631 506 530 501 458 528 445 566 411 580 406 608 362 640 329 645 317 661 800 682Z"
  />
  <path
    fill="#4966b4"
    d="M800 424L701 488 627 503 526 499 454 527 445 566 411 580 405 610 360 640 431 615 479 542 552 512 651 525Z"
  />
  <path
    fill="#172f71"
    d="M800 483L661 545 584 559 550 606 471 629 410 688 800 743Z"
  />
  <g fill="#10265d">
    {#each [575, 616, 645, 685, 724, 770, 805] as x, i}<use
        href="#pine"
        transform={'translate(' +
          x +
          ' ' +
          (622 - 21 * i - 45 * (i % 2)) +
          ') scale(' +
          (1 + i * 0.23) +
          ')'}
      />{/each}
    <path
      d="M800 588L703 655 581 677 482 726 383 744 246 792 0 744V1000H800Z"
    />
  </g>
  <path
    fill="#0c1e49"
    d="M0 664L70 700 130 713 204 759 352 794 540 834 800 797V1000H0Z"
  />
  <rect
    width="800"
    height="1000"
    filter="url(#grain)"
    opacity=".15"
    style="mix-blend-mode:overlay"
  />
</svg>
