let count=0;function tick(){if(++count<3)process.nextTick(tick);else if(count!==3)throw Error('exact limit');}process.nextTick(tick);
