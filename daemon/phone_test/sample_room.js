// A lodging room as the app would send it, and two spots by its walls. Places are in metres from one corner.

const rectangle = (x0, y0, x1, y1, z) => ({ points: [[x0, y0, z], [x1, y0, z], [x1, y1, z], [x0, y1, z]] });

export const LODGING = {
  space: "lodging",
  size: [4.4, 5.2, 2.5],
  planes: [
    { type: "wall", point: [0.0, 2.6, 1.2], normal: [1, 0, 0] },
    { type: "wall", point: [4.4, 1.0, 1.4], normal: [-1, 0, 0] },
    { type: "wall", point: [2.0, 0.0, 1.1], normal: [0, 1, 0] },
    { type: "wall", point: [1.5, 5.2, 1.0], normal: [0, -1, 0] },
    { type: "floor", point: [1.0, 1.0, 0.0], normal: [0, 0, 1] },
  ],
  furniture_tops: [
    rectangle(1.6, 2.0, 2.2, 2.6, 0.75), rectangle(3.6, 4.4, 4.3, 5.1, 0.55), rectangle(3.7, 2.2, 4.3, 3.6, 0.72),
  ],
  wall_spots: [
    { x: 0.0, y: 3.4, z: 1.2, yaw: 0 }, { x: 0.0, y: 3.4, z: 1.9, yaw: 0 }, { x: 4.4, y: 2.0, z: 1.2, yaw: 180 },
    { x: 4.4, y: 3.2, z: 1.9, yaw: 180 }, { x: 3.0, y: 5.2, z: 1.9, yaw: -90 }, { x: 3.0, y: 0.0, z: 1.9, yaw: 90 },
  ],
  obstacles: [{ points: [[3.8, 0.0, 0.0], [3.8, 1.2, 0.0], [3.8, 1.2, 2.0], [3.8, 0.0, 2.0]] }],
  desks: [],
};

export const CAMERA_SPOTS = [
  { x: 0.6, y: 0.6, z: 0.95, yaw: 45, kind: "furniture" },
  { x: 0.6, y: 4.7, z: 0.95, yaw: -45, kind: "furniture" },
];

export const HELPER = { x: 2.0, y: 2.4, z: 0.8 };       // a second phone, whose place we know, for the calibration

export const POSE_ERROR = { xy: 0.05, z: 0.025, yaw: 1.5, tilt: 1.0 };
