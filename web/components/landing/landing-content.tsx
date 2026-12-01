"use client";

import { useCallback, useEffect, useRef, useState, type FocusEvent, type CSSProperties } from "react";
import { Heart, MessageCircle, Users, CalendarDays, Plus } from "lucide-react";
import "@/styles/landing-content.css";

const heroPanels = [
  { title: "Your wellbeing", detail: "A little time for how you feel.", image: "/brand/website/hero-wellbeing-v1.jpg", className: "wellbeing" },
  { title: "Your care", detail: "A closer connection to your care team.", image: "/brand/website/hero-care-v1.jpg", className: "care" },
  { title: "Your circle", detail: "Shared experiences. A sense of belonging.", image: "/brand/website/hero-circle-v1.jpg", className: "circle" },
];

const features = [
  { title: "Make room for you.", text: "Check in with your mood and look back at how you’ve been feeling.", icon: Heart, className: "pink" },
  { title: "Keep care close.", text: "Message your care team in a private conversation, all in one place.", icon: MessageCircle, className: "lilac" },
  { title: "Find your people.", text: "Share experiences in a moderated community and listen in to live Spaces.", icon: Users, className: "coral" },
  { title: "Know what’s next.", text: "Keep your program information, upcoming sessions and updates together.", icon: CalendarDays, className: "blue" },
];

const journey = [
  { title: "Through pregnancy.", text: "Make room for yourself as your world changes.", image: "/brand/website/journey-pregnancy-v1.jpg", className: "pause" },
  { title: "Into postpartum.", text: "Keep care and connection close in a new chapter.", image: "/brand/website/journey-postpartum-v1.jpg", className: "connect" },
  { title: "With your circle.", text: "A place for conversations and shared experiences.", image: "/brand/website/journey-community-v1.jpg", className: "continue" },
  { title: "Your wellbeing.", text: "Make time for how you feel, one check-in at a time.", image: "/brand/website/journey-wellbeing-v1.jpg", className: "wellbeing" },
  { title: "Care, closer.", text: "A private conversation with your care team.", image: "/brand/website/journey-care-v1.jpg", className: "care" },
];

const questions = [
  { question: "What is MotherWell?", answer: "MotherWell brings wellbeing check-ins, care-team messaging, community and program information into one app for pregnancy and postpartum life." },
  { question: "What can I do in the app?", answer: "You can check in with how you feel, view your check-in history, connect with your care team, explore the community and keep up with your program’s sessions and updates. What’s available depends on your account and program." },
  { question: "Who will I be messaging?", answer: "Messages are private conversations with your care team. Conversations with other members belong in the Community, through posts, comments and live audio Spaces." },
  { question: "What are Spaces?", answer: "Spaces are live audio conversations inside MotherWell. Join to listen, then request the microphone if you’d like to contribute. A host approves speaking requests, and you choose when to turn on your microphone." },
  { question: "Do I have to share a check-in every day?", answer: "No. Check-ins are optional. You can choose the mood that feels closest to yours when you’re ready, and return to your recent check-ins in the app." },
  { question: "Is MotherWell an emergency service?", answer: "MotherWell is not an emergency service. If you are in immediate danger, contact your local emergency services. The app’s Emergency & Crisis Support area provides a separate route to available support resources." },
];

function useMotionEnvironment() {
  const [reducedMotion, setReducedMotion] = useState(true);
  const [visible, setVisible] = useState(false);
  useEffect(() => {
    const media = window.matchMedia("(prefers-reduced-motion: reduce)");
    const updateMotion = () => setReducedMotion(media.matches);
    const updateVisibility = () => setVisible(!document.hidden);
    updateMotion();
    updateVisibility();
    media.addEventListener("change", updateMotion);
    document.addEventListener("visibilitychange", updateVisibility);
    return () => {
      media.removeEventListener("change", updateMotion);
      document.removeEventListener("visibilitychange", updateVisibility);
    };
  }, []);
  return { reducedMotion, visible };
}

const desktopJourney = [...journey, ...journey, ...journey];
const journeyCount = journey.length;
const actualSlide = (position: number) => ((position % journeyCount) + journeyCount) % journeyCount;

export function LandingContent() {
  const { reducedMotion, visible } = useMotionEnvironment();
  const [activePanel, setActivePanel] = useState(0);
  const [heroStopped, setHeroStopped] = useState(false);
  const [heroHovered, setHeroHovered] = useState(false);
  const [heroFocused, setHeroFocused] = useState(false);
  const [journeyFrame, setJourneyFrame] = useState<{ current: number; previous: number | null; serial: number }>({ current: 1, previous: null, serial: 0 });
  const [journeyStopped, setJourneyStopped] = useState(false);
  const [journeyHovered, setJourneyHovered] = useState(false);
  const [journeyFocused, setJourneyFocused] = useState(false);
  const [openQuestion, setOpenQuestion] = useState<number | null>(null);
  const [phoneLayout, setPhoneLayout] = useState(true);
  const [desktopCursor, setDesktopCursor] = useState(journeyCount + 1);
  const [desktopAnimated, setDesktopAnimated] = useState(true);
  const [desktopTransition, setDesktopTransition] = useState<number | null>(null);
  const phoneLayoutNow = useRef(true);
  const desktopPosition = useRef(journeyCount + 1);
  const pendingMove = useRef(0);
  const restoreFrames = useRef<number[]>([]);
  const moving = useRef(false);
  const mounted = useRef(true);
  const currentJourney = useRef(1);
  const frameSerial = useRef(0);
  const reducedMotionNow = useRef(reducedMotion);
  reducedMotionNow.current = reducedMotion;
  const pointer = useRef<{ x: number; y: number } | null>(null);
  const readyImages = useRef(new Map<string, Promise<boolean>>());
  const activeJourney = journeyFrame.current;
  const journeyInteraction = useRef({ stopped: false, hovered: false, focused: false });
  journeyInteraction.current = { stopped: journeyStopped, hovered: journeyHovered, focused: journeyFocused };
  const ensureJourneyImage = useCallback((source: string) => {
    const cached = readyImages.current.get(source);
    if (cached) return cached;
    const ready = new Promise<boolean>((resolve) => {
      const image = new window.Image();
      image.onload = () => {
        if (image.decode) void image.decode().then(() => resolve(true), () => resolve(image.naturalWidth > 0));
        else resolve(true);
      };
      image.onerror = () => resolve(false);
      image.src = source;
    });
    readyImages.current.set(source, ready);
    return ready;
  }, []);
  const finishJourneyFade = useCallback((serial: number) => {
    if (serial !== frameSerial.current) return;
    moving.current = false;
    setJourneyFrame((frame) => frame.serial === serial && frame.previous !== null ? { ...frame, previous: null } : frame);
  }, []);
  const finishDesktopSlide = useCallback((serial: number) => {
    if (serial !== frameSerial.current) return;
    moving.current = false;
    setDesktopTransition(null);
    const position = desktopPosition.current;
    if (position < journeyCount || position >= journeyCount * 2 || reducedMotionNow.current) {
      const normalized = journeyCount + actualSlide(position);
      setDesktopAnimated(false);
      desktopPosition.current = normalized;
      setDesktopCursor(normalized);
      restoreFrames.current.push(requestAnimationFrame(() => {
        restoreFrames.current.push(requestAnimationFrame(() => {
          if (frameSerial.current === serial && !phoneLayoutNow.current) setDesktopAnimated(true);
        }));
      }));
    }
  }, []);
  const moveJourney = useCallback(async (step: number, automatic = false) => {
    if (moving.current || (!phoneLayoutNow.current && !desktopAnimated && !reducedMotionNow.current)) return;
    moving.current = true;
    const operation = ++pendingMove.current;
    const previous = currentJourney.current;
    const next = actualSlide(previous + step);
    const ready = await Promise.all([-1, 0, 1].map((offset) => ensureJourneyImage(journey[actualSlide(next + offset)].image)));
    if (operation !== pendingMove.current) return;
    if (!mounted.current || document.hidden || ready.some((loaded) => !loaded) || (automatic && (reducedMotionNow.current || journeyInteraction.current.stopped || journeyInteraction.current.hovered || journeyInteraction.current.focused))) {
      moving.current = false;
      return;
    }
    currentJourney.current = next;
    const animate = !reducedMotionNow.current;
    const serial = ++frameSerial.current;
    if (phoneLayoutNow.current) {
      setJourneyFrame({ current: next, previous: animate ? previous : null, serial });
      if (!animate) moving.current = false;
    } else {
      setJourneyFrame({ current: next, previous: null, serial });
      if (animate) {
        desktopPosition.current += step;
        setDesktopCursor(desktopPosition.current);
        setDesktopTransition(serial);
      } else {
        desktopPosition.current = journeyCount + next;
        setDesktopAnimated(false);
        setDesktopCursor(desktopPosition.current);
        setDesktopTransition(null);
        moving.current = false;
        restoreFrames.current.push(requestAnimationFrame(() => {
          restoreFrames.current.push(requestAnimationFrame(() => {
            if (frameSerial.current === serial && !phoneLayoutNow.current) setDesktopAnimated(true);
          }));
        }));
      }
    }
  }, [desktopAnimated, ensureJourneyImage]);
  const leaveFocus = (event: FocusEvent<HTMLElement>, update: (focused: boolean) => void) => {
    if (!event.currentTarget.contains(event.relatedTarget as Node | null)) update(false);
  };

  useEffect(() => {
    if (reducedMotion || !visible || heroStopped || heroHovered || heroFocused) return;
    const timer = window.setTimeout(() => { if (!document.hidden) setActivePanel((current) => (current + 1) % heroPanels.length); }, 5000);
    return () => window.clearTimeout(timer);
  }, [activePanel, heroStopped, heroHovered, heroFocused, reducedMotion, visible]);
  useEffect(() => {
    if (reducedMotion || !visible || journeyStopped || journeyHovered || journeyFocused || journeyFrame.previous !== null || (!phoneLayout && (desktopTransition !== null || !desktopAnimated))) return;
    const timer = window.setTimeout(() => { if (!document.hidden) void moveJourney(1, true); }, 5000);
    return () => window.clearTimeout(timer);
  }, [journeyFrame, journeyStopped, journeyHovered, journeyFocused, reducedMotion, visible, moveJourney, phoneLayout, desktopTransition, desktopAnimated]);
  useEffect(() => {
    if (journeyFrame.previous === null) return;
    const timer = window.setTimeout(() => finishJourneyFade(journeyFrame.serial), reducedMotion ? 0 : 1100);
    return () => window.clearTimeout(timer);
  }, [journeyFrame, finishJourneyFade, reducedMotion]);
  useEffect(() => {
    if (desktopTransition === null) return;
    const timer = window.setTimeout(() => finishDesktopSlide(desktopTransition), reducedMotion ? 0 : 740);
    return () => window.clearTimeout(timer);
  }, [desktopTransition, finishDesktopSlide, reducedMotion]);
  useEffect(() => {
    const media = window.matchMedia("(max-width: 480px)");
    const updateLayout = () => {
      if (phoneLayoutNow.current === media.matches) return;
      phoneLayoutNow.current = media.matches;
      setPhoneLayout(media.matches);
      ++pendingMove.current;
      const serial = ++frameSerial.current;
      moving.current = false;
      setDesktopTransition(null);
      setJourneyFrame({ current: currentJourney.current, previous: null, serial });
      desktopPosition.current = journeyCount + currentJourney.current;
      setDesktopAnimated(false);
      setDesktopCursor(desktopPosition.current);
      restoreFrames.current.push(requestAnimationFrame(() => {
        restoreFrames.current.push(requestAnimationFrame(() => {
          if (frameSerial.current === serial) setDesktopAnimated(true);
        }));
      }));
    };
    updateLayout();
    media.addEventListener("change", updateLayout);
    return () => {
      media.removeEventListener("change", updateLayout);
      ++pendingMove.current;
      restoreFrames.current.forEach(cancelAnimationFrame);
    };
  }, []);
  useEffect(() => {
    mounted.current = true;
    journey.forEach((item) => { void ensureJourneyImage(item.image); });
    return () => { mounted.current = false; };
  }, [ensureJourneyImage]);

  return <>
    <section className="mw-hero mw-content-width" id="home" aria-labelledby="mw-hero-title">
      <div className="mw-hero-copy">
        <p className="mw-eyebrow"><span aria-hidden="true" /> A little space for you</p>
        <h1 id="mw-hero-title">Feel.<br />Connect.<br /><span>Belong.</span></h1>
        <p className="mw-hero-description">Through pregnancy, postpartum, and all the moments in between. Find wellbeing, care and community in your corner.</p>
        <a className="mw-content-button" href="#support">Discover MotherWell</a>
        <p className="mw-hero-note mw-hero-note--desktop">Your chapter. Your pace. Your people.</p>
      </div>
      <div className="mw-hero-showcase"
        onPointerEnter={(event) => { if (event.pointerType === "mouse") setHeroHovered(true); }}
        onPointerLeave={(event) => { if (event.pointerType === "mouse") setHeroHovered(false); }}
        onFocusCapture={() => setHeroFocused(true)}
        onKeyDown={(event) => { if (event.key === "Escape") setHeroStopped(true); }}
        onBlurCapture={(event) => leaveFocus(event, setHeroFocused)}
      >
      <div className="mw-hero-panels" data-active={activePanel} aria-label="Explore MotherWell">
        {heroPanels.map((panel, index) => <button
          type="button"
          className={`mw-hero-panel mw-hero-panel--${panel.className}${activePanel === index ? " is-active" : ""}`}
          key={panel.title}
          aria-pressed={activePanel === index}
          aria-label={`${panel.title}. ${panel.detail}`}
          onPointerEnter={(event) => { if (event.pointerType === "mouse") setActivePanel(index); }}
          onFocus={() => setActivePanel(index)}
          onClick={() => setActivePanel(index)}
        >
          <img src={panel.image} alt="" width="800" height="1120" fetchPriority={index === 0 ? "high" : "auto"} />
          <span className="mw-hero-panel-shade" />
          <span className="mw-hero-title-vertical" aria-hidden="true">{panel.title}</span>
          <span className="mw-hero-caption-active" aria-hidden="true"><span className="mw-hero-title-horizontal">{panel.title}</span><span className="mw-hero-detail-horizontal">{panel.detail}</span></span>
        </button>)}
      </div>
      <p className="mw-hero-note mw-hero-note--mobile">Your chapter. Your pace. Your people.</p>
      </div>
    </section>

    <section className="mw-support mw-content-width" id="support" aria-labelledby="mw-support-title">
      <div className="mw-support-copy">
        <p className="mw-eyebrow">Made around your everyday</p>
        <h2 id="mw-support-title">A little support.<br />A lot of <em>you.</em></h2>
        <p>Some days call for a quiet check-in. Others, a conversation. MotherWell makes room for the different ways you need to feel supported.</p>
        <a className="mw-content-button" href="#how-it-works">Find your rhythm</a>
      </div>
      <div className="mw-feature-stage">
        <div className="mw-feature-backdrop" aria-hidden="true"><span /><span /><span /></div>
        <div className="mw-feature-grid">
          {features.map(({ title, text, icon: Icon, className }) => <article className={`mw-feature-card mw-feature-card--${className}`} key={title}>
            <span className="mw-feature-icon"><Icon size={23} strokeWidth={1.7} aria-hidden="true" /></span>
            <h3>{title}</h3><p>{text}</p>
          </article>)}
        </div>
      </div>
    </section>

    <section className="mw-journey" id="how-it-works" aria-labelledby="mw-journey-title">
      <div className="mw-content-width">
        <div className="mw-journey-heading"><div><p className="mw-eyebrow">There’s no one way to do this</p><h2 id="mw-journey-title">More room to be <em>you.</em></h2></div><p>Small moments of connection,<br className="mw-desktop-break" /> through every chapter of motherhood.</p></div>
        <div className="mw-journey-carousel" role="region" aria-roledescription="carousel" aria-label="Every chapter with MotherWell"
          onPointerEnter={(event) => { if (event.pointerType === "mouse") setJourneyHovered(true); }}
          onPointerLeave={(event) => { if (event.pointerType === "mouse") setJourneyHovered(false); }}
          onFocusCapture={() => setJourneyFocused(true)}
          onBlurCapture={(event) => leaveFocus(event, setJourneyFocused)}
          onKeyDown={(event) => { if (event.key === "Escape") setJourneyStopped(true); else if (event.key === "ArrowLeft" || event.key === "ArrowRight") { event.preventDefault(); void moveJourney(event.key === "ArrowLeft" ? -1 : 1); } }}
        >
          <div className="mw-journey-desktop-viewport" data-animate={desktopAnimated && !reducedMotion} tabIndex={0} aria-label="Use left and right arrow keys to explore chapters. Escape stops automatic rotation."
            onPointerDown={(event) => { pointer.current = { x: event.clientX, y: event.clientY }; event.currentTarget.setPointerCapture(event.pointerId); }}
            onPointerCancel={() => { pointer.current = null; }}
            onPointerUp={(event) => { const start = pointer.current; pointer.current = null; if (!start) return; const x = event.clientX - start.x; const y = event.clientY - start.y; if (Math.abs(x) > 40 && Math.abs(x) > Math.abs(y)) void moveJourney(x < 0 ? 1 : -1); }}
          >
            <div className="mw-journey-desktop-track" style={{ "--mw-desktop-position": -desktopCursor } as CSSProperties}
              onTransitionEnd={(event) => { if (event.target === event.currentTarget && event.propertyName === "transform" && desktopTransition !== null) finishDesktopSlide(desktopTransition); }}
            >
              {desktopJourney.map((item, position) => <article key={`${position}-${item.image}`} className={`mw-journey-desktop-slide${position === desktopCursor ? " is-active" : ""}`} aria-hidden={position !== desktopCursor} aria-roledescription="slide" aria-label={`${actualSlide(position) + 1} of ${journeyCount}`}>
                <div className="mw-journey-desktop-card"><img src={item.image} alt="" draggable="false" width="800" height="1100" /><div className="mw-journey-card-shade" /><div className="mw-journey-caption"><h3>{item.title}</h3><p>{item.text}</p></div></div>
              </article>)}
            </div>
          </div>
          <div className="mw-journey-fade-stage" tabIndex={0} aria-label="Use left and right arrow keys to explore chapters. Escape stops automatic rotation."
            onPointerDown={(event) => { pointer.current = { x: event.clientX, y: event.clientY }; event.currentTarget.setPointerCapture(event.pointerId); }}
            onPointerCancel={() => { pointer.current = null; }}
            onPointerUp={(event) => { const start = pointer.current; pointer.current = null; if (!start) return; const x = event.clientX - start.x; const y = event.clientY - start.y; if (Math.abs(x) > 40 && Math.abs(x) > Math.abs(y)) void moveJourney(x < 0 ? 1 : -1); }}
          >
            {[-1, 0, 1].map((offset) => <article className={`mw-journey-fade-slot${offset === 0 ? " is-center" : " is-neighbor"}`} key={offset} aria-hidden={offset !== 0} aria-roledescription="slide" aria-label={`${actualSlide(activeJourney + offset) + 1} of ${journeyCount}`}>
              {journey.map((item, layerIndex) => {
                const current = layerIndex === actualSlide(activeJourney + offset);
                const underlay = !current && journeyFrame.previous !== null && layerIndex === actualSlide(journeyFrame.previous + offset);
                return <div className={`mw-journey-layer ${current ? "is-current" : underlay ? "is-underlay" : "is-inactive"}`} key={item.image} aria-hidden={!current}
                  onTransitionEnd={(event) => { if (offset === 0 && current && event.target === event.currentTarget && event.propertyName === "opacity" && event.currentTarget.classList.contains("is-current")) finishJourneyFade(journeyFrame.serial); }}
                >
                  <img src={item.image} alt="" draggable="false" width="800" height="1100" />
                  <div className="mw-journey-card-shade" /><div className="mw-journey-caption"><h3>{item.title}</h3><p>{item.text}</p></div>
                </div>;
              })}
            </article>)}
          </div>
          <span className="mw-carousel-announcement" aria-live={journeyStopped || reducedMotion || journeyFocused ? "polite" : "off"}>{journey[activeJourney].title}</span>
        </div>
      </div>
    </section>

    <section className="mw-faq mw-content-width" id="faq" aria-labelledby="mw-faq-title">
      <div className="mw-faq-intro"><p className="mw-eyebrow">A few things to know</p><h2 id="mw-faq-title">Good questions.<br /><em>Clear answers.</em></h2><p>Getting to know MotherWell,<br />one question at a time.</p></div>
      <div className="mw-faq-list">
        {questions.map(({ question, answer }, index) => {
          const open = openQuestion === index;
          return <div className="mw-faq-item" key={question} data-open={open}>
            <h3 className="mw-faq-question"><button type="button" className="mw-faq-trigger" id={`mw-faq-trigger-${index}`} aria-expanded={open} aria-controls={`mw-faq-answer-${index}`} onClick={() => setOpenQuestion((current) => current === index ? null : index)}><span>{question}</span><Plus size={21} strokeWidth={1.5} aria-hidden="true" /></button></h3>
            <div className="mw-faq-reveal" id={`mw-faq-answer-${index}`} role="region" aria-labelledby={`mw-faq-trigger-${index}`} aria-hidden={!open} inert={!open} data-open={open}><div className="mw-faq-reveal-inner"><div className="mw-faq-answer"><p>{answer}</p></div></div></div>
          </div>;
        })}
      </div>
    </section>
  </>;
}
